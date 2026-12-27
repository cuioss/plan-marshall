#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Thin scaffolding script for the plan-orchestrator skill.

Deliberately lean, per the orchestrator's lean posture: everything that
requires judgement stays LLM-workflow; this script owns the deterministic
operation groups below against the git-tracked orchestrator store
(``.plan/orchestrator/{slug}/``, resolved via
``file_ops.get_store_dir('orchestrator', slug)``). Every read and write of the
epic LEDGER — the header ``status.json``, the ``resume_anchor.md`` text and the
one-file-per-row ``queue/{PLAN-ID}.json`` queue — goes through
``manage-status``'s ``_orchestrator_ledger`` module, the single owner of that
per-concern layout; no code path here opens a queue row or the anchor itself.

- ``scaffold --slug S`` — create the epic directory tree (idempotent).
- ``resolve-path --slug S`` — a READ that creates no epic tree: publish where
  the store seam places the epic (``epic_dir`` — the active tree, else the
  archived one, else the would-be active path with ``exists: false``) and the
  checkout that holds the store (``store_checkout``, the one ``git -C`` target
  for ledger git operations), so the verb workflows address every direct
  Read/Write/Edit and every ledger commit through the seam's answer rather than
  through a cwd-relative path. With ``orchestrator.use_worktree`` on, a first
  call is a first use of the seam and creates the shared ledger worktree
  exactly as any other store consumer would.
- ``queue --slug S [--transition PLAN-NN --status X | --set-row PLAN-NN
  --field F --value V | --add-row PLAN-NN --slug-value SLUG --workstream WS-NN
  [--status X]]`` — a four-way surface over the plan queue's row files: read
  the whole queue, transition one plan's ``status``, set one result field
  (:data:`PLAN_ROW_FIELDS`) of one plan row, or stage one new plan row. The two
  row-locating forms read-modify-write ONE row file, and ``--add-row`` creates
  ONE new row file atomically (a duplicate id is refused by the exclusive
  create), so staging one plan never touches another plan's row.
- ``resume-summary --slug S`` — a READ that writes nothing: render the START
  HERE block (``summary``) and the Ordered Queue table (``ordered_queue``)
  through :func:`render_queue_view`'s renderers, and report ``view_current`` —
  whether the committed ``queue-view.md`` equals a fresh render. Four detectors
  run on the RENDERED START-HERE block and ride the same payload:
  ``count_divergences[]`` (a claimed count that does not match its derivation),
  ``contradictions[]`` (two mutually-exclusive claims inside one rendering),
  ``shared_slugs[]`` (N queued rows sharing one slug), and
  ``epic_slug_matches[]`` (any queued row whose slug equals the epic slug).
  All four report and none rewrites.
- ``emit-state --slug S`` — a READ that answers whether an emit may be
  outstanding: it counts ``launched`` and ``running`` rows together (the slot
  figure ``R``) and derives ``outstanding_emit`` from the decision log's
  ``emit-record:`` lines against the queue rows, reporting ``unknown`` when the
  log or an emitted plan's row could not be read.
- ``regenerate-view --slug S`` — write the generated, git-tracked
  ``queue-view.md`` atomically from :func:`render_queue_view`. It is also the
  remedy for a merge conflict in that file: it never reads the file it writes,
  and it refuses — writing nothing — when a source file it renders from cannot
  be read, so regeneration cannot paper over a genuine source conflict.
- ``migrate-layout --slug S`` — convert a monolithic-layout ledger (active or
  archived) into the per-concern files, preserving every value, strip the two
  generated blocks out of ``epic.md`` leaving every hand-written byte in place,
  and write a fresh ``queue-view.md``. Idempotent (``already_migrated``).
- ``archive --slug S`` — relocate a *closed* epic tree to
  ``.plan/archived-orchestrators/{slug}/`` (a mechanical, post-close
  directory move that requires no judgement; refuses a non-closed epic).
- ``compact --slug S`` — the ledger-compaction stage ``workflow/cleanup.md``
  Phase B calls: verify the invariants (bidirectional queue reconciliation and
  relocation-pointer reachability), then regenerate ``queue-view.md`` through
  the SAME writer ``regenerate-view`` uses, and report every abstention. It
  makes no ``epic.md`` write. Refuses a closed epic (``refused_closed``):
  compaction is a live-epic operation only. The narrative-versus-settled
  RELOCATION judgement is NOT here; it stays LLM.
- ``corpus {epics,enumerate,read,spec-skills,cross-check,surfaces,declaration-currency,verdicts,lint-done-whens,set-verdict,dependencies,append-deliverable}`` — the
  epic population and the epic's staged
  spec corpus: enumerate every epic slug in the store (``epics`` — the one
  slug-free verb, partitioned into active and archived, publishing the roots it
  walked and the population size so a zero names the directory it came from),
  reconcile the queue rows against the
  ``plans/PLAN-*.md`` spec files in BOTH directions, return one staged spec
  file body through the sanctioned script-mediated read path (``read`` — the
  compliant alternative to a direct ``Read`` of the ledger tree), cross-check those specs
  against sibling epics and live plans for duplicate work (the arm a single
  ledger structurally cannot perform, scored on ``manage-status
  sibling-collision-check``'s two classes; the queried epic's own dated archive
  snapshot and the plan-less sentinel's directory are never candidates, and the
  payload names each exclusion with a stated count; beside that scan population
  the payload publishes the launch-gate population — in-flight rows, anything
  unreadable and every live plan — and counts every spec left out of it under a
  declared exclusion reason), publish every spec's DECLARED
  ``## Expected Surface`` with its derivation status and the population the
  comparison was drawn from (``surfaces`` — the read verb the disjointness gate
  decides on, so that verdict is a parser decision rather than a reader's
  judgement over a rendered cell), publish each spec's declared dependencies with
  each dependency's current state and the dependency admission verdict
  (``dependencies`` — the read the fourth ``next`` admission test decides on),
  reconcile a landed footprint against OTHER
  staged specs' declared surfaces by symmetric difference with containment
  (``declaration-currency`` — the cross-spec direction with its own unevaluated
  state and reported footprint base anchor), and read/write the re-grounding
  verdict field defined once in
  ``persona-plan-orchestrator/standards/orchestration-model.md``
  § Re-Grounding Verdict Field. ``set-verdict`` is the group's verdict write
  action and the ONLY code path that formats a ``verdict:`` line; ``verdicts``
  is the only one that interprets one. ``append-deliverable`` appends one
  deliverable (read from a staged file) to a staged spec and is the group's
  other write action.
- ``cleanup restart-check --slug S`` — the restart-readiness verdict: one row
  per observed signal, each carrying its own three-valued verdict, its own
  evidence, and the population it was derived from, plus the floor over every
  row and the sample instant. The ``registry_parity`` row compares the plugin
  registry pin against the executor version through the shared
  ``plugin_registry`` reader. An unreadable observation resolves
  to ``indeterminate`` and never to ``not_ready``.
- ``profile {list,get,set}`` — the epic's plan-profile surface: list the
  profile documents ``standards/plan-profiles/`` holds, read one epic's
  ``plan_profile`` pointer together with the document it names (a pointer naming
  no document is reported as unevaluated, with ADR-019's stated fallback to
  ``default``), and set the pointer validated against the documents present. An
  unknown name is refused and writes nothing. The verb carries no profile's
  RULES — a consumer reads the document the pointer names.
- ``inbox {write,amend,supersede,close-stream,validate,list,read,archive,
  migrate-archive,detect,landing-check}`` — the epic's plan-writable channel and
  its orchestrator-side drain: append one ``inbox/{sender_id}-{NNN}.md`` message
  to the epic queue — or, when ``--target-plan`` names a plan that is currently
  RUNNING, DELIVER it to that plan's mailbox at ``inbox/to/{plan_id}/`` instead,
  correct a filed message body in place (``amend`` — preserves ``created``,
  stamps a monotonic ``revision``), retire a message in favour of a successor
  (``supersede`` — tombstone-style), mark a sender's stream ended
  (``close-stream``), validate an existing message against the envelope schema,
  enumerate the queued messages with their validation verdicts and lifecycle,
  read the messages DELIVERED to one plan's mailbox (``read --plan-id`` —
  fail-open: an absent epic, an absent or unlistable mailbox, an unreadable
  message and a malformed envelope all return ``status: success``, with
  ``mailbox_state`` naming which kind of zero, so an advisory that could not be
  read never blocks the reading plan and never renders as a confident empty),
  retire a consumed message to ``inbox/archive/{sender}/``, fold a flat archive
  into that per-sender layout (``migrate-archive``), classify a plan's
  ``source_id`` pointer as orchestrated, or report whether a landing message
  carries its required machine-readable facts (``landing-check``). Backed by
  :mod:`_orchestrator_inbox`;
  the write boundary is enforced by construction there (no caller-supplied
  output path exists). ``landing-check`` additionally carries the drain-time
  surface-expansion delta as a first-class field: the landing's realized
  footprint (``--realized-paths``, from the merged diff) reconciled against
  its declared surface (``--declared-paths``) with the footprint base anchor
  reported beside the counts, so an in-flight expansion is detectable at
  drain time with no manual diff. The owed-landing verdict
  (``classify_owed_landing`` / ``reconcile_queue_vs_landings``) rides the
  existing ``list`` payload through the same handler — no new verb, same
  CLI shape — so the drain distinguishes owed (a live plan with an
  unconsumed landing message) from no-news from drain state alone.
  (``landing-check`` carries only the surface-expansion delta; the
  queue-wide owed verdict is a ``list``-payload field.)
- ``land status | snapshot [--extend] | bind --pr-number N | resync --pr-number
  N --merge-commit-sha SHA`` — the deterministic steps of landing the shared
  ledger worktree onto the base branch: report the land state, commit and push
  the ledger paths, record the PR that carries them, and replay the tree onto
  the new base once that PR has landed. Backed by :mod:`_orchestrator_land`;
  every verb refuses with ``land_requires_use_worktree`` while
  ``orchestrator.use_worktree`` is off.
- ``preflight --plan-id ID`` — invoke ``platform_runtime runtime-info`` and
  write the returned payload as the per-plan ``client.toon`` pre-flight
  artifact, settling the plan's title state best-effort on the way.
  Best-effort throughout: a collector failure degrades (drop, report
  ``degraded: true``) and never blocks plan start.

The ``kind=orchestrator`` ledger schema is owned by
``manage-status/standards/status-lifecycle.md``; the header and the anchor are
created via ``manage-status create --store orchestrator``, never by this script.
A ledger still in the monolithic layout (a ``status.json`` carrying the queue
or the anchor) is REFUSED with ``legacy_layout`` by every verb that reads the
queue, naming ``migrate-layout`` as the remedy — it is never read as an empty
ledger. No implementation-side capability (no build/CI/source verbs) exists here.
"""

import argparse
import fnmatch
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import plan_logging
import plugin_registry
import spec_skills
from _cmd_sibling_collision import (
    _OVERLAP_JOIN,
    _iter_active_plan_dirs,
    _normalize_path,
    _read_request_source,
)
from _orchestrator_inbox import (
    INBOX_SUBDIR,
    KINDS,
    RUNNING_STATUS,
    SENDER_TYPES,
    InboxCounts,
    _row_identities,
    cmd_inbox_amend,
    cmd_inbox_archive,
    cmd_inbox_close_stream,
    cmd_inbox_detect,
    cmd_inbox_landing_check,
    cmd_inbox_list,
    cmd_inbox_migrate_archive,
    cmd_inbox_read,
    cmd_inbox_supersede,
    cmd_inbox_validate,
    cmd_inbox_write,
    inbox_counts,
    runbook_plan_name,
)
from _orchestrator_land import (
    cmd_land_bind,
    cmd_land_resync,
    cmd_land_snapshot,
    cmd_land_status,
)
from _orchestrator_ledger import (
    LANE_PLAN_MARSHALL,
    LANE_RUNBOOK,
    LEDGER_ABSENT,
    LEDGER_LEGACY,
    LEDGER_OK,
    LEDGER_UNREADABLE,
    QUEUE_GUARD_FILE,
    QUEUE_UNLISTABLE,
    ROW_FIELDS,
    VALID_LANE_VOCABULARY,
    LedgerRead,
    QueueRead,
    archive_dir,
    archived_row_path,
    assemble_view,
    create_row,
    held_guard,
    legacy_layout_error,
    migrate_document,
    mutate_row,
    probe_header,
    queue_order_key,
    read_archived_rows,
    read_header,
    read_row_file,
    read_rows,
    row_path,
    set_metadata_field,
    view_path,
    write_layout,
)
from epic_spec_parser import (
    APPEND_MARKER,
    DELIVERABLE_ABSENT,
    DELIVERABLE_EMPTY,
    DELIVERABLE_PARSED,
    DELIVERABLE_STATES,
    DELIVERABLE_UNREADABLE,
    DELIVERABLES_HEADING_RE,
    DEPENDENCY_STATES,
    DEPENDENCY_UNREADABLE,
    EXPECTED_SURFACE_HEADING_RE,
    INTENT_APPEND,
    INTENT_REWRITE,
    INTENT_WEIGHTS,
    PLAN_ID_PREFIXED_SEGMENT,
    PLAN_ID_SEGMENT,
    SpecClaim,
    UnclassifiableSpecError,
    classify_spec,
    content_mask,
    numbered_item_indices,
    plan_id_of,
    read_spec_facts,
    resolves_as_surface_entry,
)
from file_ops import (
    atomic_write_file,
    cwd_checkout_root,
    get_archived_orchestrator_dir,
    get_orchestrator_store_root,
    get_store_dir,
    get_worktree_root,
    now_utc_iso,
    output_toon,
    safe_main,
)
from input_validation import validate_plan_id
from marketplace_paths import names_real_plan
from orchestrator_worktree import OrchestratorStoreUnavailable, orchestrator_use_worktree
from toon_parser import parse_toon, serialize_toon

ORCHESTRATOR_STORE = 'orchestrator'

# Epic subdirectories per the layout contract in
# persona-plan-orchestrator/standards/orchestration-model.md.
EPIC_SUBDIRS = ('workstreams', 'plans', 'landings', 'logs', INBOX_SUBDIR)

# --- plan-profile -----------------------------------------------------------
#
# The epic's chosen strategy for creating plans, distributing deliverables and
# handling leftovers. The pointer is an epic-metadata entry beside
# ``parallelization_scope``; the profiles themselves are documents under the
# skill's ``standards/plan-profiles/`` and this module only resolves, lists and
# validates the pointer. It carries no rule of a profile: a consumer reads the
# document the pointer names.

#: The epic-metadata key holding the plan-profile name.
PLAN_PROFILE_METADATA_FIELD = 'plan_profile'

#: The profile an epic carries when it records none, and the one ADR-019 falls
#: back to — with the fallback stated — when a pointer names no document.
DEFAULT_PLAN_PROFILE = 'default'

#: Documents in ``standards/plan-profiles/`` that describe the set rather than
#: BEING a profile: never offered as a selectable name.
PLAN_PROFILE_NON_PROFILE_DOCS = frozenset({'readme', 'readme.md', 'index', 'index.md'})

#: The name grammar a selectable plan-profile obeys. A pointer is validated
#: against it before it is resolved or rendered, so a metadata value carrying
#: newlines or Markdown is reported as invalid rather than reaching a rendering.
PLAN_PROFILE_NAME_RE = re.compile(r'^[a-z0-9][a-z0-9-]*$')

FILE_STATUS = 'status.json'

#: The marker ``status`` appends to a staged RUNBOOK row whose lane worktree
#: already exists: the lane started but the row was never transitioned, so the
#: queue would otherwise show it as merely staged.
STARTED_NOT_TRANSITIONED = 'started, not transitioned'

# The per-row RESULT fields ``queue --set-row`` may write. Deliberately narrow:
# ``status`` stays outside the set (a status change and a landing stamp are
# independent events, so a status is written by ``--transition`` or seeded once
# by ``--add-row``, never patched as a result), and ``id``/``slug``/
# ``workstream`` are row identity, not result, so they are seeded at row
# creation — by ``decompose`` or by ``--add-row`` — and never patched. ``lane``
# is settable because a staged plan's lane is an operator decision that may
# change before the plan starts, which is exactly what a settable field is for.
PLAN_ROW_FIELDS = frozenset({'lane', 'plan_marshall_plan_id', 'pr', 'landing'})

# --- the plan-queue status vocabulary ---------------------------------------
#
# The three sets below are the DECLARING sources. Every other status set in this
# module is derived from them by construction, so a status added to one of them
# cannot be legal in one place and unknown in another. Which statuses are legal
# at all is an operator-level decision settled against the live ledger and
# recorded in ``persona-plan-orchestrator/standards/orchestration-model.md``
# § Plan-Status Vocabulary; this module enacts that decision and does not take it.

#: The statuses at which a plan row is still LIVE — its work is unfinished, so
#: the row belongs in the Ordered Queue and may still transition. ``parked`` is
#: live by the same reading: paused work is unfinished work, and a parked plan
#: resumes onto the surface it declared.
LIVE_PLAN_STATUSES = ('staged', 'launched', 'running', 'parked')

#: The live statuses at which a plan row is IN FLIGHT — its plan has been handed
#: to an executing session, so its surface is being written right now. These and
#: only these make a spec a launch-gate candidate by row status: a ``staged`` or
#: ``parked`` row is live but nobody is working on it, so it cannot collide with
#: a plan about to be launched. Built from the shared :data:`RUNNING_STATUS`
#: binding plus the ``launched`` token, so the running token is not re-spelled.
IN_FLIGHT_PLAN_STATUSES = ('launched', RUNNING_STATUS)

# An in-flight status is a live one by definition. Checked at construction
# because the gate classifier reads "live and not in flight" as its last
# exclusion reason.
assert set(IN_FLIGHT_PLAN_STATUSES) <= set(LIVE_PLAN_STATUSES), (
    f'IN_FLIGHT_PLAN_STATUSES {IN_FLIGHT_PLAN_STATUSES} must be a subset of LIVE_PLAN_STATUSES {LIVE_PLAN_STATUSES}'
)

#: The terminal statuses at which a row SHIPPED. These and ONLY these owe the
#: result links :data:`SHIPPED_REQUIRED_FIELDS`, so they alone drive the
#: completeness gap marker — a row that closed without shipping has no PR and no
#: landing record to point at, and marking one incomplete would report a gap that
#: cannot exist. ``analyze`` writes ``shipped``; ``landed`` is the legal
#: alternative spelling a landing-stamped row may carry. Nothing is asserted here
#: about which of the two the live corpus currently holds: such a claim goes stale
#: the moment a row is written, and the tally is derivable from the ledger itself.
SHIPPED_PLAN_STATUSES = ('shipped', 'landed')

#: The terminal statuses at which a row closed WITHOUT shipping. Four distinct end
#: states, each owing its reader a different remedy and none expressible by any
#: other member: ``superseded`` — the work was absorbed by a named successor row;
#: ``transferred`` — it moved to another epic's ledger; ``retired`` — it was
#: withdrawn and no successor carries it; ``resolved`` — the defect closed with no
#: plan work at all. Recording one of these as ``parked`` keeps the row clear of
#: ``next`` while saying something untrue about it, and that substitution is what
#: this set exists to remove.
CLOSED_UNSHIPPED_PLAN_STATUSES = ('superseded', 'transferred', 'retired', 'resolved')

#: Statuses at which a plan row is FINISHED, by union of the two terminal sets
#: above so neither can be omitted from it. A terminal row never returns to the
#: live queue; whether it additionally owes result links is
#: :data:`SHIPPED_PLAN_STATUSES`' question, not this one.
TERMINAL_PLAN_STATUSES = (*SHIPPED_PLAN_STATUSES, *CLOSED_UNSHIPPED_PLAN_STATUSES)

#: The closed status vocabulary ``queue --transition --status`` may write and
#: ``queue --add-row --status`` may seed. DERIVED by union from the live and
#: terminal sets rather than re-listed, so a status added to either is legal here
#: by construction. Declared as a ``frozenset`` (membership, no order) like
#: :data:`PLAN_ROW_FIELDS`, published in ``plan-orchestrator/SKILL.md`` under the
#: machine-locatable status-vocabulary anchor, and validated by :func:`cmd_queue`
#: with the ``invalid_field`` error.
VALID_STATUS_VOCABULARY = frozenset((*LIVE_PLAN_STATUSES, *TERMINAL_PLAN_STATUSES))

#: The result links a SHIPPED row must carry, in the fixed order the gap marker
#: names them.
SHIPPED_REQUIRED_FIELDS = ('pr', 'landing')

#: The three declaring sets, named so the construction check below can report
#: WHICH ones it compared rather than only that they disagreed.
_DECLARED_STATUS_SETS = {
    'LIVE_PLAN_STATUSES': LIVE_PLAN_STATUSES,
    'SHIPPED_PLAN_STATUSES': SHIPPED_PLAN_STATUSES,
    'CLOSED_UNSHIPPED_PLAN_STATUSES': CLOSED_UNSHIPPED_PLAN_STATUSES,
}
_DECLARED_STATUS_COUNT = sum(len(members) for members in _DECLARED_STATUS_SETS.values())

# The three declaring sets must be pairwise disjoint and free of repeats, and
# NOTHING above derives that: the union that builds VALID_STATUS_VOCABULARY is a
# frozenset, so a status listed twice — in one set or across two — is absorbed
# silently and the vocabulary still reads correct. The damage lands downstream,
# where one token would be simultaneously live and excluded from the live queue,
# or simultaneously owe result links and be exempt from them. Comparing the
# summed membership against the distinct union catches BOTH shapes in one check,
# because either drops the union's size. Checked at construction for the same
# reason the GENERATED_BLOCKS pair below is: neither direction can pass silently.
assert _DECLARED_STATUS_COUNT == len(VALID_STATUS_VOCABULARY), (
    f'the declaring status sets {_DECLARED_STATUS_SETS} carry {_DECLARED_STATUS_COUNT} '
    f'member(s) but resolve to {len(VALID_STATUS_VOCABULARY)} distinct status(es): a status '
    'is repeated within one set or shared between two, and the frozenset union absorbs the '
    'difference silently'
)

#: The fields one staged row file is seeded with, in the order ``--add-row``
#: writes them: the three identity fields the caller supplies, the status it
#: starts at, its LANE (seeded with the default, which is not a result field and
#: so is not empty), the RESULT fields (:data:`PLAN_ROW_FIELDS` minus ``lane``)
#: seeded EMPTY because a staged row has landed nothing yet, and ``seq`` — the
#: queue-order key the ledger module allocates at create time as the local
#: maximum plus one, so the rendered order reproduces staging order. A seeded row
#: carries every field of a row file, so the order is NOT re-listed here: it is
#: the ledger module's :data:`_orchestrator_ledger.ROW_FIELDS`, the single
#: definition of the row field order, and a field added there is seeded here by
#: construction. :data:`PLAN_ROW_FIELDS` and :func:`_set_row_field` are untouched
#: by the append path, which writes a whole row rather than patching a field of
#: one.
ADD_ROW_SEED_FIELDS = ROW_FIELDS

#: The status an appended row starts at when the caller names none. ``--status``
#: is OPTIONAL on the append form precisely because this default is the
#: overwhelmingly common case: a row is staged first and transitioned later.
ADD_ROW_DEFAULT_STATUS = 'staged'

#: The plan-id grammar ``--add-row`` accepts, ANCHORED to the whole argument.
#: The segment itself is owned by ``epic_spec_parser`` and imported rather than
#: re-spelled — a fourth hand-rolled plan-id regex is exactly the drift that
#: single definition exists to prevent. The anchoring is added HERE because the
#: shared segment is deliberately unanchored so a prose scan can match one
#: mid-sentence; an unanchored ``search`` would accept ``PLAN-01 and friends``.
#:
#: The tail anchor is ``\Z``, NOT ``$``. Python's ``$`` also matches immediately
#: before a trailing newline, so ``^…$`` would accept ``PLAN-01\n`` — and the
#: newline would then ride into ``row['id']``. Because ``_append_plan_row``
#: compares ids by exact string, that newline-bearing id never collides with the
#: clean row already queued, so the same logical plan appends twice and the
#: ``duplicate_plan_id`` guard below is evaded by one trailing byte. ``\Z``
#: matches only at the true end of the string and closes that hole.
_ADD_ROW_PLAN_ID_RE = re.compile(rf'^{PLAN_ID_SEGMENT}\Z')

#: The three-valued verdict of the appended row's spec-presence probe. ``absent``
#: and ``unlistable`` are held apart because they are two DIFFERENT zeros:
#: ``absent`` is a measured negative — the plans directory was listed and holds
#: no spec for this id, a staging gap the caller closes by writing one — while
#: ``unlistable`` is no observation at all, because the directory could not be
#: read. Folding the second into the first would report an unmeasured tree as a
#: confidently empty one (ADR-019).
SPEC_PRESENCE_PRESENT = 'present'
SPEC_PRESENCE_ABSENT = 'absent'
SPEC_PRESENCE_UNLISTABLE = 'unlistable'

#: The four-valued verdict of the queue-write header probe
#: (:func:`_probe_status_document`), held apart for the same ADR-019 reason the
#: spec-presence vocabulary above is: a header that is NOT THERE, one that IS
#: there but cannot be read as a JSON object, and one still in the monolithic
#: layout are different facts, and they owe the operator different remedies.
#: :data:`STATUS_DOC_OBJECT` deliberately includes the EMPTY document ``{}`` — a
#: valid, if bare, per-concern header. :data:`STATUS_DOC_LEGACY` is a header that
#: still carries the queue or the anchor: it is refused with ``legacy_layout``
#: and never written into, because a row file staged beside a legacy ``plans[]``
#: would split one queue across two representations.
STATUS_DOC_ABSENT = 'absent'
STATUS_DOC_NON_OBJECT = 'non_object'
STATUS_DOC_OBJECT = 'object'
STATUS_DOC_LEGACY = 'legacy_layout'

#: The ledger header read states (``_orchestrator_ledger``) mapped onto the
#: write-side vocabulary above. An unreadable header — unreadable bytes, bytes
#: that do not parse, or a non-object — is one write-side fact: not an object.
_HEADER_STATE_TO_STATUS_DOC = {
    LEDGER_ABSENT: STATUS_DOC_ABSENT,
    LEDGER_UNREADABLE: STATUS_DOC_NON_OBJECT,
    LEDGER_LEGACY: STATUS_DOC_LEGACY,
    LEDGER_OK: STATUS_DOC_OBJECT,
}

# --- corpus group ----------------------------------------------------------

# The epic subdirectory holding the staged plan specs, and the filename shape
# the layout contract gives them (``plans/PLAN-NN-{plan_slug}.md``).
PLANS_SUBDIR = 'plans'
SPEC_GLOB = 'PLAN-*.md'

#: The subdirectory a landed plan's spec is relocated into, inside
#: :data:`PLANS_SUBDIR` — the spec-side twin of the ledger layout module's
#: ``queue/archive/``. Created on first use by the archive verb, never
#: scaffolded, so a corpus that has archived nothing carries no empty directory.
PLANS_ARCHIVE_SUBDIR = 'archive'

#: The epic subdirectory holding one charter per workstream, and the archive
#: subdirectory an emptied workstream's charter is relocated into.
WORKSTREAMS_SUBDIR = 'workstreams'
WORKSTREAMS_ARCHIVE_SUBDIR = 'archive'
WORKSTREAM_GLOB = 'WS-*.md'

#: The archive verb's per-plan outcome tokens. ``SKIP_*`` are the refusals: a
#: plan the verb must not strand, named while the other plans of a sweep still
#: move. ``half_archived`` is the pair invariant — a row and its spec move
#: together or not at all. ``live_row`` is the status guard: a non-terminal row
#: is live work and no form of the verb touches it.
ARCHIVE_SKIP_LIVE_ROW = 'live_row'
ARCHIVE_SKIP_AMBIGUOUS_SPEC = 'ambiguous_spec'
ARCHIVE_SKIP_MOVE_FAILED = 'move_failed'
ARCHIVE_SKIP_ARCHIVE_UNLISTABLE = 'archive_unlistable'
ARCHIVE_SKIP_SHIPPED_UNSTAMPED = 'shipped_unstamped'
ARCHIVE_SKIP_LANDING_MESSAGE_PENDING = 'landing_message_pending'
ARCHIVE_SKIP_HALF_ARCHIVED = 'half_archived'
ARCHIVE_SKIP_ARCHIVE_CONFLICT = 'archive_conflict'
ARCHIVE_SKIP_INBOX_UNREADABLE = 'inbox_unreadable'

#: The two homes one epic tree can occupy, named once so the enumeration's
#: partition keys and its per-root ``scope`` columns cannot drift apart. An epic
#: is ACTIVE while ``orchestrator/{slug}`` holds it and ARCHIVED once ``archive``
#: has relocated it to ``archived-orchestrators/{slug}``. The same slug can
#: legitimately appear in BOTH — a partially relocated epic — which is why the
#: partitions are reported separately and the distinct population is derived
#: from their union rather than assumed to be their sum.
SCOPE_ACTIVE = 'active'
SCOPE_ARCHIVED = 'archived'

#: A syntactically valid entry id that names no real epic, used ONLY to resolve
#: the two store ROOTS as the PARENT of a resolved entry. Taking the parent of an
#: entry resolved through the existing store resolvers keeps the
#: directory names (``orchestrator/``, ``archived-orchestrators/``) owned solely
#: by ``file_ops``: this module holds no second copy of them, so a layout change
#: moves this walk with it instead of leaving it pointing at a stale directory.
#: The probe is never joined onto anything that is read, written or created.
_ROOT_PROBE_ENTRY = 'root-probe'

#: The suffix an epic's DATED ARCHIVE SNAPSHOT appends to the epic's own slug:
#: ``-YY-MM-DD``, optionally followed by a two-digit ordinal ``-NN``. Every group
#: is exactly two ASCII digits. The single definition of that grammar — matched
#: with ``fullmatch`` against the WHOLE remainder of a directory name once the
#: slug has been taken off its front, so the name as a whole is anchored
#: at both ends: ``{slug}-extra-26-09-21`` (something between slug and date),
#: ``{slug}-2026-09-21`` (a four-digit year) and ``{slug}-26-09`` (a truncated
#: date) are all outside it. Consumed by :func:`_is_dated_snapshot_of` only.
_DATED_SNAPSHOT_SUFFIX_RE = re.compile(r'-[0-9]{2}-[0-9]{2}-[0-9]{2}(?:-[0-9]{2})?')

# ``RUNNING_STATUS`` — a row at this status is enumerated but carries
# ``excluded_reason`` so a caller cannot re-scope it: re-scoping a spec
# mid-execution changes the brief under a running plan (orchestration-model.md
# § Cleanup Contract, running-row exclusion). The token is defined once, in
# ``_orchestrator_inbox`` (which also needs it for the inbox deliverability
# guard), and imported above so the two modules cannot drift.

# The re-grounding verdict field. The grammar is defined ONCE, in
# ``persona-plan-orchestrator/standards/orchestration-model.md``
# § Re-Grounding Verdict Field; these constants are its only implementation.
VERDICT_KEYS = ('verdict', 'checked_at', 'by', 'rescoped', 'evidence')
VERDICT_VALUES = ('corroborated', 'contradicted', 'unverifiable')
RESCOPED_VALUES = ('yes', 'no', 'n/a')
VERDICT_SEPARATOR = ' | '
# At most four splits, so ``evidence`` is the whole remainder of the line and a
# ``' | '`` inside the evidence text survives intact.
VERDICT_MAX_SPLITS = len(VERDICT_KEYS) - 1
VERDICT_PREFIX = f'{VERDICT_KEYS[0]}:'
# The verdict reported for a bullet that does not parse. Never a fourth member of
# VERDICT_VALUES: it is a parse outcome, not a settlement. Named apart from the
# readiness vocabulary's :data:`READINESS_INDETERMINATE` even though the two share
# a spelling — they are independent vocabularies, and one binding for both would
# let a change to either silently move the other.
VERDICT_INDETERMINATE = 'indeterminate'
BLOCKING_RESCOPED = 'no'
CONTRADICTED = 'contradicted'
NOT_APPLICABLE = 'n/a'

#: The claim-section PARSE-COVERAGE vocabulary: how much of one spec's
#: ``## Claim Labels`` section the parser could read. It is INDEPENDENT of
#: :data:`VERDICT_VALUES` (a settlement reached about one claim) and of
#: :data:`READINESS_ORDER` (a restart signal), so it carries its own bindings for
#: the same reason :data:`READINESS_INDETERMINATE` does — one binding shared
#: across two vocabularies lets a change to either silently move the other. The
#: one point of contact is deliberate and one-way: an ``unreadable`` section with
#: no section-scoped verdict is reported as :data:`VERDICT_INDETERMINATE`, which
#: is a parse outcome in both vocabularies and a settlement in neither.
CLAIM_SECTION_ABSENT = 'absent'
CLAIM_SECTION_EMPTY = 'empty'
CLAIM_SECTION_UNREADABLE = 'unreadable'
CLAIM_SECTION_PARSED = 'parsed'
#: The WHOLE vocabulary, ordered from least to most read. ``claim_section_states``
#: is derived from this tuple rather than from the states actually observed, so a
#: state no spec is in publishes a stated zero instead of vanishing from the tally.
CLAIM_SECTION_STATES = (
    CLAIM_SECTION_ABSENT,
    CLAIM_SECTION_EMPTY,
    CLAIM_SECTION_UNREADABLE,
    CLAIM_SECTION_PARSED,
)

#: The DECLARED-SURFACE derivation vocabulary: what one spec's
#: ``## Expected Surface`` resolved to, and therefore whether the disjointness
#: gate may compare it at all. The first three are the single reader's own
#: three-class verdict (``epic_spec_parser``); the last two are the states that
#: reader signals by refusing to classify, kept apart here because they are two
#: different zeros and collapsing them is the defect this vocabulary exists to
#: remove — a spec whose section is ABSENT is not a spec that declared an EMPTY
#: surface, and neither is a spec that could not be READ.
SURFACE_DECLARATIVE = 'declarative'
SURFACE_DERIVED = 'derived'
SURFACE_PROSE = 'prose'
SURFACE_ABSENT = 'absent'
SURFACE_UNREADABLE = 'unreadable'

#: The WHOLE vocabulary, ordered from most to least resolved. The class tally is
#: derived from this tuple rather than from the states actually observed, so a
#: state no spec is in publishes a stated zero instead of vanishing from the
#: tally (ADR-014: an aggregation names its producers and suppresses no element
#: silently).
SURFACE_STATES = (
    SURFACE_DECLARATIVE,
    SURFACE_DERIVED,
    SURFACE_PROSE,
    SURFACE_ABSENT,
    SURFACE_UNREADABLE,
)

#: The states that CANNOT substantiate a disjointness verdict. Everything except
#: ``declarative`` is here: a ``derived`` surface is a function of other plans'
#: and names no paths of its own, a ``prose`` one resolves to none, and
#: ``absent`` / ``unreadable`` produce no declaration to compare. An overlap
#: check over any of them returns ``indeterminate``, NEVER ``disjoint`` — a spec
#: contributing no rows is INVISIBLE to the file-overlap matcher, so its clean
#: reading is silence rather than a checked negative. Governing authority:
#: ADR-019 (a surface that measures reports coverage alongside its result, and
#: reserves the clean verdict for "evaluated, nothing found").
SURFACE_INDETERMINATE_STATES = frozenset(SURFACE_STATES) - {SURFACE_DECLARATIVE}

#: Named once so the payload states its governing authority rather than leaving a
#: reader to infer the rule from the field names.
SURFACE_GOVERNING_AUTHORITY = (
    'ADR-019 — an absent or unresolvable declaration resolves to indeterminate, never to disjoint'
)

# --- verdict staleness (content-scoped derivation) ---------------------------
#
# A re-grounding verdict's ``stale`` flag answers *may this claim's grounding be
# outdated?*, and the only evidence that can answer it is whether the spec's own
# DECLARED surface moved between ``checked_at`` and HEAD. A bare
# ``checked_at != HEAD`` inequality answers a DIFFERENT question — *did anything,
# from any epic, land?* — and since the orchestrator ledger is itself git-tracked,
# a sibling epic's ``.plan/orchestrator/**`` commit makes that inequality true
# almost always, degenerating the flag into a constant that discriminates nothing.
#
# The six bases below are the CLOSED vocabulary every row's ``staleness_basis`` is
# drawn from, so a conservative fallback is legible AS a fallback rather than
# hiding inside a bare boolean. The technique mirrors ``phase-6-finalize``'s
# ``verdict_currency`` (its ``REASON_*`` tokens plus ``_REASON_DETAIL`` map): an
# equal-SHA short-circuit decided before anything is resolved, a two-tree
# ``git diff`` rather than a commit walk, and fail-closed on every uncertainty.

#: The two shas name the same tree, so nothing beneath the claim can have moved.
#: Decided FIRST, before any surface resolution and before any diff, mirroring the
#: precedent's equal-SHA short-circuit that consults none of them.
STALENESS_HEAD_UNCHANGED = 'head_unchanged'

#: The spec's declared surface WAS compared against the tree difference and no
#: declared entry was touched — a checked negative, the only clean reading.
STALENESS_SURFACE_UNCHANGED = 'declared_surface_unchanged'

#: At least one changed path matched a declared entry, by exact match or by
#: ``/``-boundary containment. The matched paths ride the row as the evidence.
STALENESS_SURFACE_TOUCHED = 'declared_surface_touched'

#: The spec's ``## Expected Surface`` is in some :data:`SURFACE_INDETERMINATE_STATES`
#: member, so it contributes no comparable path set at all. Fail-closed to
#: ``stale: true``: a surface that could not be compared is not an unchanged one.
STALENESS_SURFACE_NOT_DECLARATIVE = 'surface_not_declarative'

#: The two-tree diff could not be computed — an unreadable HEAD, a ``checked_at``
#: git can no longer resolve, or a git failure. Fail-closed for the same reason:
#: an empty difference read off a command that failed is not a measured zero.
STALENESS_DIFF_UNAVAILABLE = 'tree_diff_unavailable'

#: The verdict bullet did not parse, so it carries no ``checked_at`` to anchor a
#: comparison to. The row is already :data:`VERDICT_INDETERMINATE` with
#: ``admits: false``; its ``stale`` stays false because no staleness was ever
#: computed, and THIS basis is what says so rather than a bare boolean.
STALENESS_VERDICT_UNPARSED = 'verdict_unparsed'

#: The WHOLE vocabulary, in reporting order. ``staleness_basis_tally`` is derived
#: from this tuple rather than from the bases actually observed, so a basis no row
#: is in publishes a stated zero instead of vanishing from the tally (ADR-014).
STALENESS_BASES = (
    STALENESS_HEAD_UNCHANGED,
    STALENESS_SURFACE_UNCHANGED,
    STALENESS_SURFACE_TOUCHED,
    STALENESS_SURFACE_NOT_DECLARATIVE,
    STALENESS_DIFF_UNAVAILABLE,
    STALENESS_VERDICT_UNPARSED,
)

#: Human phrasing per basis, keyed by the token so the two cannot drift — the
#: shape ``verdict_currency._REASON_DETAIL`` established. Published beside each
#: tally row, so every basis states what it MEANS exactly once per payload rather
#: than leaving a reader to infer it from the token spelling.
_STALENESS_BASIS_DETAIL: dict[str, str] = {
    STALENESS_HEAD_UNCHANGED: (
        'the anchor sha names the current HEAD so the claim is still grounded in this very tree'
    ),
    STALENESS_SURFACE_UNCHANGED: (
        'the tree difference between the anchor sha and HEAD touches no path the spec declares '
        'so the grounding this claim rests on did not move'
    ),
    STALENESS_SURFACE_TOUCHED: (
        'the tree difference touches at least one path the spec declares so the grounding may no longer hold'
    ),
    STALENESS_SURFACE_NOT_DECLARATIVE: (
        'the spec declares no comparable surface so no advance can be proven non-invalidating — '
        'reporting stale is the fail-closed answer'
    ),
    STALENESS_DIFF_UNAVAILABLE: (
        'the tree difference between the anchor sha and HEAD could not be computed so nothing was compared'
    ),
    STALENESS_VERDICT_UNPARSED: (
        'the verdict bullet does not parse so it carries no anchor sha and no staleness was computed for it'
    ),
}

#: Named once so the payload states its governing authority rather than leaving a
#: reader to infer the rule from the field names, exactly as the sibling corpus
#: verbs already do.
STALENESS_GOVERNING_AUTHORITY = (
    'ADR-019 — a surface that could not be compared names the fallback basis it fell back to '
    'and fails closed, never a bare stale flag indistinguishable from a checked one'
)

# --- the CANDIDATE side of the cross-check comparison ------------------------
#
# ``SURFACE_STATES`` above measures the SPEC side of ``corpus cross-check``: every
# own spec is tallied over the whole derivation vocabulary, so a class no spec is
# in publishes a stated zero. The two constants below give the OTHER half of the
# comparison the same treatment. Without them a ``file_overlap_match_count: 0``
# cannot distinguish *every candidate was compared and none overlapped* from *no
# candidate surface was derivable and nothing was compared* — an unchecked
# negative wearing a clean verdict's clothes.

#: The three CANDIDATE classes one spec is scored against, named once and in
#: reporting order. ``sibling_epic_spec`` and ``corpus_spec`` are spec candidates
#: resolved through :func:`_spec_record`; ``live_plan`` is the cross-ledger
#: candidate, an active plan. The per-kind tally is derived from this tuple rather than
#: from the kinds a given corpus happens to hold, so a kind with no candidates
#: publishes stated zeros instead of vanishing from the breakdown.
CANDIDATE_KIND_SIBLING_EPIC_SPEC = 'sibling_epic_spec'
CANDIDATE_KIND_LIVE_PLAN = 'live_plan'
CANDIDATE_KIND_CORPUS_SPEC = 'corpus_spec'
CANDIDATE_KINDS = (
    CANDIDATE_KIND_SIBLING_EPIC_SPEC,
    CANDIDATE_KIND_LIVE_PLAN,
    CANDIDATE_KIND_CORPUS_SPEC,
)

#: The CANDIDATE-side derivation vocabulary: whether one candidate contributed a
#: comparable surface to the file-overlap matcher, and — when it did not — which
#: of the two different zeros it is. ``indeterminate`` is a candidate that WAS
#: read and declared nothing comparable (a spec in any
#: :data:`SURFACE_INDETERMINATE_STATES` state, or a live plan neither surface
#: source supplied a surface for); ``unreadable`` is a candidate nothing could read at all. Collapsing
#: them would report an unread candidate as a read-and-empty one.
#:
#: This vocabulary is INDEPENDENT of :data:`SURFACE_STATES` — it measures
#: contribution to the matcher, not how a declaration was authored — so it
#: carries its own bindings for the same reason :data:`READINESS_INDETERMINATE`
#: does: one binding shared across two vocabularies lets a change to either
#: silently move the other.
CANDIDATE_COMPARABLE = 'comparable'
CANDIDATE_INDETERMINATE = 'indeterminate'
CANDIDATE_UNREADABLE = 'unreadable'

#: The WHOLE vocabulary, ordered from most to least resolved. The per-kind tally
#: is derived from this tuple rather than from the states actually observed,
#: mirroring the :data:`SURFACE_STATES` / :data:`CLAIM_SECTION_STATES`
#: construction (ADR-014: an aggregation names its producers and suppresses no
#: element silently).
CANDIDATE_DERIVATION_STATES = (
    CANDIDATE_COMPARABLE,
    CANDIDATE_INDETERMINATE,
    CANDIDATE_UNREADABLE,
)

#: The candidate states that contributed NO row to the file-overlap matcher.
#: Derived by subtraction so a state added to the vocabulary later is
#: non-contributing unless it is explicitly ``comparable`` — a new class cannot
#: default into counting as checked by being forgotten here.
CANDIDATE_NON_CONTRIBUTING_STATES = frozenset(CANDIDATE_DERIVATION_STATES) - {CANDIDATE_COMPARABLE}

#: Named once so the candidate-side payload states its governing authority rather
#: than leaving a reader to infer the rule from the field names, exactly as the
#: surface side already does.
CANDIDATE_GOVERNING_AUTHORITY = (
    'ADR-019 — a file-overlap count of 0 beside a non-zero candidate-indeterminate '
    'count is an unchecked negative, never a clean pass'
)

#: Why one spec candidate is left OUT of the launch-gate population, named once
#: and in EVALUATION order — the first reason that applies is the one reported.
#: The scan population above is every candidate the cross-check read; the gate
#: population is the part of it that can still collide with a plan about to be
#: launched. ``epic_archived`` and ``epic_closed`` are facts about the epic the
#: spec sits in (its store location, its header phase); ``row_terminal`` and
#: ``row_not_in_flight`` are facts about the spec's own queue row. The vocabulary
#: is closed, and the per-kind exclusion tally is derived from this tuple rather
#: than from the reasons a given store happens to produce, so a reason nothing
#: fell under publishes a stated zero.
GATE_EXCLUDED_EPIC_ARCHIVED = 'epic_archived'
GATE_EXCLUDED_EPIC_CLOSED = 'epic_closed'
GATE_EXCLUDED_ROW_TERMINAL = 'row_terminal'
GATE_EXCLUDED_ROW_NOT_IN_FLIGHT = 'row_not_in_flight'
GATE_EXCLUSION_REASONS = (
    GATE_EXCLUDED_EPIC_ARCHIVED,
    GATE_EXCLUDED_EPIC_CLOSED,
    GATE_EXCLUDED_ROW_TERMINAL,
    GATE_EXCLUDED_ROW_NOT_IN_FLIGHT,
)

#: What the gate classifier could NOT read for one spec that stays a gate
#: candidate, named once and in the order the reads are attempted. A spec with
#: one of these causes may be in flight and nothing established that it is not,
#: so it counts as a non-comparable gate candidate whatever its surface
#: declares: an unknown row status says nothing about whether the declared
#: surface is still the one being written. ``spec_file_unreadable`` is the spec
#: file itself; ``epic_status_unreadable`` is a sibling epic's header that
#: cannot be read or carries no phase; the remaining five are facts about the
#: queue row the spec should join. The per-spec ``reason`` names the cause, so a
#: refusal says which read failed rather than blaming the surface.
GATE_UNREAD_SPEC_FILE = 'spec_file_unreadable'
GATE_UNREAD_EPIC_STATUS = 'epic_status_unreadable'
GATE_UNREAD_QUEUE = 'queue_unlistable'
GATE_UNREAD_ROW_FILE = 'row_file_unreadable'
GATE_UNREAD_ROW_MISSING = 'row_not_joined'
GATE_UNREAD_ROW_AMBIGUOUS = 'row_ambiguous'
GATE_UNREAD_ROW_STATUS = 'row_status_unknown'
GATE_UNREAD_CAUSES = (
    GATE_UNREAD_SPEC_FILE,
    GATE_UNREAD_EPIC_STATUS,
    GATE_UNREAD_QUEUE,
    GATE_UNREAD_ROW_FILE,
    GATE_UNREAD_ROW_MISSING,
    GATE_UNREAD_ROW_AMBIGUOUS,
    GATE_UNREAD_ROW_STATUS,
)

#: Where one live plan's comparison surface came from, named once and in the
#: order the sources are tried. ``affected_files`` is the plan's captured
#: footprint; ``source_spec`` is the declared surface of the one spec the plan
#: was launched from, used only while no footprint has been captured; ``none``
#: is a plan no surface was established for — its source spec supplied none, or
#: its footprint could not be read — which stays indeterminate.
LIVE_SURFACE_AFFECTED_FILES = 'affected_files'
LIVE_SURFACE_SOURCE_SPEC = 'source_spec'
LIVE_SURFACE_NONE = 'none'
LIVE_SURFACE_SOURCES = (
    LIVE_SURFACE_AFFECTED_FILES,
    LIVE_SURFACE_SOURCE_SPEC,
    LIVE_SURFACE_NONE,
)

#: How many files one own spec must share with a single gate candidate before
#: the overlap is put to the operator. One shared file is common between plans
#: that do not collide in practice, so it never fires the prompt; from two files
#: on, whether the overlap is a problem is the operator's decision. Each entry
#: of a pair's overlap row counts as one file, a directory or recursive-glob
#: containment included.
OVERLAP_PROMPT_MIN_SHARED_FILES = 2

# --- declaration-currency (cross-spec reconciliation) -----------------------
#
# The per-spec comparison states for ``corpus declaration-currency``. They mirror
# the three-way ``_cmd_reconcile_scope`` pair vocabulary (agree / disagree /
# vacuous) plus the distinct unevaluated state a spec whose surface cannot be
# evaluated reports. An unevaluated spec never reads as disjointness — it is
# named in ``could_not_check`` and counted apart from the checked-and-clean set,
# per ADR-019. Consumed read-only as the comparison-half pattern; the
# manage-references CLI surface is untouched.

#: Both sides established, at least one non-empty, neither difference carries a member.
CURRENCY_AGREE = 'agree'

#: Both sides established and at least one difference carries a member.
CURRENCY_DISAGREE = 'disagree'

#: Both sides established and both empty — nothing was compared, never an agreement.
CURRENCY_VACUOUS = 'vacuous'

#: The spec side could not be evaluated (any SURFACE_INDETERMINATE_STATES member
#: or an unreadable spec file). No comparison was made; no difference keys are
#: published for the pair beyond the state marker.
CURRENCY_UNEVALUATED = 'unevaluated'

#: The whole per-spec state vocabulary, in reporting order.
CURRENCY_STATES: tuple[str, ...] = (
    CURRENCY_AGREE,
    CURRENCY_DISAGREE,
    CURRENCY_VACUOUS,
    CURRENCY_UNEVALUATED,
)

#: The default footprint base anchor: the remote-tracking ref the footprint is
#: resolved against so a stale local base never silently inflates it.
CURRENCY_DEFAULT_BASE = 'origin/main'

#: A base ref is caller-supplied text that reaches ``git rev-parse``. Only this
#: closed shape is accepted — letters, digits and the ref punctuation — so no
#: shell metacharacter, option flag or command substitution can ride into argv.
_CURRENCY_BASE_RE = re.compile(r'^[A-Za-z0-9_./-]+$')

#: A resolved base must be exactly one commit SHA — full hex, single line —
#: so a revision range or option-like ref can never ride into the reported
#: ``footprint_base_sha`` as multi-line output.
_CURRENCY_SHA_RE = re.compile(r'^[0-9a-f]{40,64}$')

#: What one verdict row is ADDRESSED BY. A ``claim``-scoped row carries its real
#: zero-based ordinal; a ``section``-scoped row settles the section as a whole and
#: carries ``claim_index: -1``, this module's not-applicable marker (mirroring
#: ``verdict_line: -1``), never an addressable ordinal.
SCOPE_CLAIM = 'claim'
SCOPE_SECTION = 'section'
#: The ``claim_index`` a section-scoped row and a section-scoped stamp report.
NO_CLAIM_INDEX = -1

# --- resume-summary self-validation ----------------------------------------

#: The count claims a rendered START-HERE block can assert about the plan queue,
#: each paired with the derivation it is checked against. ``row``/``plan`` are
#: the whole population; the rest are per-status tallies read from ``plans[]``.
#:
#: The per-status members are DERIVED from :data:`VALID_STATUS_VOCABULARY` rather
#: than re-listed, so the detector's population is exactly the set of statuses a
#: row may legally carry. A status legal in the vocabulary but absent from this
#: tuple would yield no divergence check for it — a claim about it would pass
#: unexamined — and the sorted order keeps the derived alternation stable across
#: runs rather than riding the ``frozenset`` iteration order.
COUNT_CLAIM_NOUNS = ('rows', 'plans', *sorted(VALID_STATUS_VOCABULARY))

#: The noun alternation, DERIVED from :data:`COUNT_CLAIM_NOUNS` so that tuple is the
#: single source defining the population. A noun that is already plural (ends in
#: ``s``) contributes an optional-``s`` form matching both numbers; every other noun
#: is a status name that does not pluralise and contributes itself literally. The
#: derivation rule reads the noun's own spelling, so it introduces no second list to
#: keep in step. Deriving matters because :func:`_derive_counts` builds its keys from
#: ``COUNT_CLAIM_NOUNS`` alone: a noun present in a hand-written alternation but absent
#: from the tuple would make :func:`_count_divergences` raise ``KeyError`` at
#: ``derived[key]``.
_COUNT_CLAIM_ALTERNATION = '|'.join(f'{noun[:-1]}s?' if noun.endswith('s') else noun for noun in COUNT_CLAIM_NOUNS)

#: One count claim plus the short tail that follows it. The tail is captured in a
#: LOOKAHEAD so a SCOPED claim can be recognised (see :data:`_SCOPED_CLAIM_RE`)
#: without the scan consuming it: a consuming tail would advance the cursor past
#: the next claim, so a sentence asserting two counts would only ever have its
#: first one checked.
_COUNT_CLAIM_RE = re.compile(
    r'(?<![\w.])(?P<value>\d+)\s+(?P<noun>' + _COUNT_CLAIM_ALTERNATION + r')\b'
    r'(?=(?P<tail>.{0,12}))',
    re.IGNORECASE,
)

#: A qualifier immediately after a count claim scopes it to a SUB-population, so
#: the claim is not comparable to the whole-epic derivation. This is the
#: denominator trap: "12 rows in WS-01" is correctly different from the epic's
#: 30 rows, and reporting that as a divergence is the false positive that would
#: teach every reader to ignore the detector.
#: The leading ``^\s*`` anchors at the start of the twelve-character tail
#: :data:`_COUNT_CLAIM_RE` captured mid-line, NOT at the start of a document
#: line, so it is a token separator and not an indentation rule — see the
#: markdown-line-scanner block below for the regexes that do carry one.
_SCOPED_CLAIM_RE = re.compile(r'^\s*(in|of|for|under|within|across|from)\b', re.IGNORECASE)

#: A capacity claim of the recorded ``R = N of M`` shape. Two such claims over
#: the SAME denominator that disagree on the numerator cannot both hold in one
#: rendering, and each half is individually plausible — which is why the
#: contradiction is only visible by reading the rendering as a whole.
_RATIO_CLAIM_RE = re.compile(r'R\s*=\s*(?P<numerator>\d+)\s+of\s+(?P<denominator>\d+)', re.IGNORECASE)

# --- cleanup group ---------------------------------------------------------

#: The readiness vocabulary, ordered WORST-FIRST. The order IS the floor: the
#: overall verdict is ``min`` over the signals under this order,
#: so a single unobservable signal degrades the report to ``indeterminate`` and
#: only a definite hazard reaches ``not_ready``. Keeping the two apart is the
#: point — collapsing an unobservable signal into a failing one is the
#: confident-signal defect this verb exists to remove.
READINESS_ORDER = ('not_ready', 'indeterminate', 'ready')
READY = 'ready'
NOT_READY = 'not_ready'
#: The readiness verdict for an arm whose surface could not be observed. Distinct
#: from :data:`VERDICT_INDETERMINATE`, which is a re-grounding PARSE outcome — the
#: two vocabularies coincide in spelling only, so each carries its own binding.
READINESS_INDETERMINATE = 'indeterminate'

#: The remedy the ``registry_parity`` arm names when the plugin registry is pinned
#: behind the executor. The script lives in the plan-marshall meta-repository
#: only (ADR-020), and the arm's evidence says so beside the command.
REGISTRY_REPIN_COMMAND = 'python3 marketplace/targets/claude/registry_pin.py --apply'

#: The stamp ``generate_executor`` writes when no version was readable. It reads as
#: a version to ``plugin_registry`` (a FOUND assignment), so the parity arm names it
#: explicitly rather than letting it fall through as "could not be ordered".
_UNVERSIONED_STAMP = 'unversioned'

# --- the generated view and the compact stage -------------------------------
#
# START HERE and the Ordered Queue are DERIVED surfaces. They are rendered by ONE
# pure function, :func:`render_queue_view`, and persisted in ONE generated,
# git-tracked file, ``queue-view.md``, written by ONE writer,
# :func:`_write_queue_view` — which ``regenerate-view``, ``compact`` and
# ``migrate-layout`` all call. ``epic.md`` holds hand-written narrative only, so a
# regeneration never touches a hand-written byte and a hand edit never collides
# with a regeneration. The narrative-versus-settled RELOCATION judgement is NOT
# here — it stays with the orchestrator (``workflow/cleanup.md`` Step 8).

FILE_EPIC = 'epic.md'
FILE_SETTLED = 'settled.md'
#: The verbatim record of a live epic: ``close`` writes the freeze here, and
#: ``cleanup`` Phase B relocates settled narrative to its END (the target of the
#: pointer a relocation leaves behind).
FILE_HISTORY = 'history.md'

#: The phase at which the epic is frozen. The compact stage WRITES
#: ``queue-view.md``, so it refuses a closed epic — that tree is the frozen audit
#: record ``close`` already sealed, and compaction is a live-epic operation only.
CLOSED_PHASE = 'closed'

#: Plan statuses whose row no longer belongs in the LIVE Ordered Queue — a
#: shipped row belongs in its landing record, and a row that closed without
#: shipping is finished either way. Shares :data:`TERMINAL_PLAN_STATUSES`'
#: membership by construction so the two never drift; named apart to document the
#: queue-exclusion intent. The alias is deliberately over the FINISHED set rather
#: than the shipped one: exclusion asks whether the work is done, never whether
#: it produced a PR. The renderer excludes these rows BY CONSTRUCTION, so no
#: post-render invariant re-checks the table.
LIVE_QUEUE_EXCLUDED_STATUSES = TERMINAL_PLAN_STATUSES

#: The two GENERATED marker pairs a monolithic-layout ``epic.md`` carried, keyed
#: by the block name that rides in the marker comment, in emission order. They
#: are no longer written anywhere: ``migrate-layout`` is their only reader, and
#: it REMOVES them (with the generated-block guidance comment above each) so the
#: converted ``epic.md`` keeps every hand-written byte and nothing generated.
GENERATED_BLOCKS = ('resume-summary', 'ordered-queue')

#: The opening of the guidance comment the monolithic template placed above each
#: generated block. ``migrate-layout`` removes that comment together with the
#: block it described, and only a comment opening with exactly this text: any
#: other comment is hand-written and stays.
_GENERATED_GUIDANCE_OPENER = '<!-- GENERATED BLOCK'

#: The ``abstained[]`` treatment ``compact`` reports for every ``##`` section of
#: ``epic.md``. The stage makes no ``epic.md`` write at all, so every section is
#: preserved verbatim — and it is still NAMED, because a report that lists only
#: what changed cannot be told apart from one that silently dropped something.
TREATMENT_PRESERVED = 'preserved_verbatim'

#: The fixed header comment every rendered ``queue-view.md`` opens with. It is the
#: whole operating instruction for a reader who meets the file on a plain clone
#: or in a merge conflict, and it carries no timestamp and no machine-local path,
#: so two machines rendering the same ledger state write byte-identical files.
_VIEW_HEADER = (
    "<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, "
    'resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug {slug}`. '
    'On a merge conflict in this file, do not merge it by hand: merge the source files, run '
    '`orchestrator regenerate-view --slug {slug}`, and `git add` the result. -->'
)


def _begin_marker(name: str) -> str:
    return f'<!-- BEGIN GENERATED: {name} -->'


def _end_marker(name: str) -> str:
    return f'<!-- END GENERATED: {name} -->'


#: The bullet and ordered-list markers an entry may be written with, as ONE
#: alternation. The entry grammar (:data:`_ENTRY_BULLET_RE`), the pointer reader
#: and the keep-marker opener all compose it, so a marker added to the grammar is
#: read by every one of them instead of by the entry splitter alone.
_LIST_MARKER = r'(?:[-*+]|\d+[.)])'


#: A settled-narrative relocation pointer left at a section's origin in
#: ``epic.md``. It names the destination FILE and heading in double quotes, so
#: the compact stage can verify the pointer RESOLVES — a reader following the old
#: path must land on the content, not on absence. Two targets are legal: the
#: mid-life ``settled.md`` a pre-existing pointer names, and ``history.md``, which
#: ``cleanup`` Phase B relocates settled narrative into. The capture is
#: generalised rather than replaced, so a pointer written before the relocation
#: target changed still resolves against the file it names.
#:
#: ⛔ The match is ANCHORED on the pointer marker — the ``↪`` glyph, or the
#: ``Archived to`` / ``Relocated to`` phrasing — AND on a line of its own, because
#: ``epic.md`` legitimately discusses ``history.md`` in prose and every ``condense``
#: digest CITES it. A bare ``{file} § "{heading}"`` match would turn a quoted
#: subsection name in ordinary prose into a ``violated`` invariant, and a marker
#: quoted mid-sentence into a spurious ``relocated`` disposition: the false-positive
#: class this anchor removes. A pointer WRITTEN AS A LIST ITEM is still a line of
#: its own, so a leading list marker is admitted beside the block quote's ``>``
#: prefix; without it the reachability invariant never saw the pointer and a
#: dangling one reported ``ok``.
#: The relocation itself is the orchestrator's judgement act; this regex is only
#: the reachability check's parser and the disposition's reader.
#:
#: The list-marker alternation is :data:`_LIST_MARKER`, the same fragment
#: :data:`_ENTRY_BULLET_RE` is built from, so a change to the entry grammar reaches
#: every reader of it instead of leaving one behind.
_RELOCATION_POINTER_RE = re.compile(
    rf'^[ \t]*(?:>[ \t]*)?(?:{_LIST_MARKER}[ \t]+)?(?:↪[^\n]*?(?P<target_a>settled\.md|history\.md)'
    r'|(?:Archived|Relocated)\s+to\s+`?(?P<target_b>settled\.md|history\.md))'
    r'[^"\n]*§\s*"(?P<heading>[^"]+)"',
    re.MULTILINE,
)

#: Cell separator for a rendered Ordered Queue row's Surface list. A markdown
#: table cell cannot carry a bare pipe, so the joiner is a semicolon and any
#: pipe inside a path is escaped by :func:`_queue_cell` before it is emitted.
_SURFACE_JOIN = '; '

# --- markdown line scanners -------------------------------------------------
#
# The four regexes in this block are markdown construct models, and every
# line-wise scan that runs through this block runs against the mask
# :func:`_fenced_mask` builds. They are grouped here, each stating which
# CommonMark clauses it honours and which it deliberately does not, because
# three successive review rounds found the same defect class in a different
# clause of the same scanners: a line matcher that reads correctly in isolation
# while parsing a document the spec author does not see rendered.
#
# No count of the module's regexes is stated here, deliberately. Two successive
# enumerations were wrong in the same direction — each omitted a binding added
# after it was written — and a corrected count would go stale the same way on the
# next one. What matters for a reader of this block is the CommonMark contract
# below, which is a property of each scanner rather than of how many exist. A
# regex that models a markdown construct honours it; one that matches a token
# within a line (there are several elsewhere in this module) models no construct,
# so no block-indentation clause applies to it.
#
# Honoured by EVERY scanner in this block: CommonMark bounds block-level leading
# indentation to 0-3 SPACES (spec sections 2.2, 4.2 and 4.5); a fourth column of
# indentation starts an indented code block instead, so the construct is body
# text. A tab counts as four columns under the tab-stop rule, so a tab-indented
# delimiter or heading is never one. That is why the bound below is written over
# the literal space character as ``{0,3}`` and never over ``\s``: ``\s`` would
# readmit both the fourth space and the tab.
#
# NOT honoured by ANY scanner in this block, deliberately: container context.
# The scan is line-wise and tracks no block structure, so a construct nested
# inside a block quote or carried as list-item content is not recognised at its
# container-relative column, and a setext heading (a ``===`` or ``---``
# underline beneath a paragraph) does not terminate a section. Recognising
# either requires a block parser, which this module does not carry; the
# spec-authoring convention is column-0 ATX headings and top-level fences. The
# failure direction is stated at each scanner it affects.

#: The one section heading the corpus verbs ADDRESS, and the generic ATX
#: heading that TERMINATES a section body.
#:
#: ``## Expected Surface`` is deliberately NOT here. Its grammar and its reader
#: both live in ``plan-marshall:script-shared``'s :mod:`epic_spec_parser`, the
#: marketplace's single reader of that section; this module CONSUMES that reader
#: (see :func:`_spec_record` and :func:`_row_surface`) and carries no second
#: model of the heading. ``CLAIM_LABELS_HEADING_RE`` stays because it parses a
#: different section that is not relocated and retains its in-module consumer,
#: :func:`_parse_claim_section`.
#:
#: Honoured: the 0-3 space indent bound; the 1-6 character ``#`` run; the rule
#: that the run must be followed by a space, a tab, or the end of the line — so
#: ``#hashtag`` is not a heading, a seven-``#`` run is not one, and a bare
#: ``##`` line IS one; the optional trailing closing ``#`` sequence on the
#: addressed heading; and the CASE of the addressed heading title — it is
#: matched case-insensitively, so ``## claim labels`` and ``## CLAIM LABELS``
#: are recognized exactly as ``## Claim Labels`` is. A case variant is a
#: spelling of the same heading, not a different section, and treating it as
#: absent would report a confident empty section for a document that declared
#: one.
#: NOT honoured: setext headings, per the block note above. A setext underline
#: therefore fails to terminate a section, which OVER-extends the body rather
#: than truncating it — the direction that admits extra claims rather than
#: silently dropping declared ones.
CLAIM_LABELS_HEADING_RE = re.compile(r'^ {0,3}##[ \t]+Claim Labels(?:[ \t]+#+)?[ \t]*$', re.IGNORECASE)
_HEADING_RE = re.compile(r'^ {0,3}#{1,6}(?:[ \t]|$)')

#: A ``- `` list bullet, with its leading whitespace captured as ``indent``.
#:
#: NOT honoured, and this is the one DELIBERATE indentation deviation in the
#: block: CommonMark's 0-3 space allowance for a top-level list item is not
#: applied, because ``indent`` here is a NESTING PROXY rather than a block
#: position. :func:`_parse_claims` reads an empty ``indent`` as "top-level
#: claim" and any non-empty one as "child of the preceding claim", under the
#: spec-authoring convention that a claim starts at column 0 and its
#: ``verdict:`` bullet is indented beneath it. Admitting a 1-3 space indent as
#: top-level would reclassify that two-space-indented ``verdict:`` child as a
#: SECOND claim, shifting every later ``--claim-index`` — strictly worse than
#: the deviation it would remove.
#: ALSO not honoured: the ``*`` and ``+`` bullet markers and ordered list items
#: (the convention is ``-``), empty list items (a ``-`` with no content carries
#: no claim), and CommonMark's content-column rule for nesting depth. The
#: marker must be followed by a space or a tab specifically, never by ``\s`` at
#: large, so a ``---`` thematic break is not read as a bullet.
_BULLET_RE = re.compile(r'^(?P<indent>[ \t]*)-[ \t]+(?P<text>.*)$')

#: A fenced-code-block delimiter line: three-or-more backticks or tildes, with
#: any info string. Group ``fence`` carries the WHOLE RUN — both the character
#: and its length — because CommonMark closes a block only on a run of the same
#: character that is AT LEAST AS LONG as the opener: a ``~~~`` line inside a
#: backtick fence is body text, and so is a three-backtick line inside a
#: four-backtick block. Group ``info`` carries whatever follows the run, because
#: only the OPENING fence may carry an info string; a delimiter with one is body
#: text, never a close.
#:
#: Honoured: the 0-3 space indent bound on BOTH the opening and the closing
#: delimiter, independently of each other (a four-space-indented delimiter
#: inside a block is body text, not a close — spec example 99); the tab
#: exclusion that follows from the same clause; the same-character rule; the
#: at-least-as-long rule; the no-info-string-on-a-close rule; the
#: trailing-whitespace-only allowance on a close; and — enforced in
#: :func:`_fenced_mask` rather than here, because it governs only an OPENING
#: backtick fence — the rule that a backtick fence's info string may not itself
#: contain a backtick.
#: NOT honoured: container context, per the block note above. The opening
#: fence's indentation is also not stripped from the body, because the mask is
#: per-line and never reproduces block content.
#:
#: Every line-wise markdown scan below runs against the mask this builds,
#: because a ``# comment`` inside a fence is not a heading and a ``- item``
#: inside one is not a bullet. Any line-wise markdown detector owes the same
#: fence suppression for the same reason.
#: One or more CommonMark block-quote markers, at the head of a line. A quoted
#: fenced block is STILL a fence: ``> ~~~`` opens one inside the quote, so the
#: fence predicate reads a line through its quote prefix rather than around it.
#: Without the strip, a code example quoted inside an entry was read as live
#: text — a keep marker inside the example then became the orchestrator's decision.
_QUOTE_PREFIX_RE = re.compile(r'^(?: {0,3}>[ \t]?)+')

_FENCE_DELIMITER_RE = re.compile(r'^ {0,3}(?P<fence>`{3,}|~{3,})(?P<info>.*)$')

#: The backtick fence character, bound once so :func:`_fenced_mask` can name the
#: info-string clause it enforces instead of repeating a bare literal twice.
_BACKTICK = '`'

# --- token matchers (no markdown construct modelled) ------------------------

# The orchestrator spec pointer a launched plan's ``source_id`` carries, and the
# shape a spec uses to name a sibling spec. Normalized to the root-agnostic key
# ``{epic_slug}/plans/{spec_name}`` so the active and archived homes of the same
# epic yield the same origin id. Deliberately NARROW: a lesson path or an
# arbitrary repo file cited as background is NOT an origin pointer, which is what
# keeps "two specs citing the same lesson" a silent near-miss rather than a match.
SPEC_POINTER_RE = re.compile(
    r'\.plan/(?:orchestrator|archived-orchestrators)/'
    r'(?P<slug>[A-Za-z0-9_.\-]+)/plans/(?P<spec>PLAN-[A-Za-z0-9_.\-]+\.md)'
)
_CHECKED_AT_RE = re.compile(r'^[0-9a-f]{7,40}$')


def _error(slug: str, error: str, message: str, **extra: Any) -> dict[str, Any]:
    """Build the standard TOON error envelope for this script."""
    result: dict[str, Any] = {
        'status': 'error',
        'slug': slug,
        'store': ORCHESTRATOR_STORE,
        'error': error,
        'message': message,
    }
    result.update(extra)
    return result


def _validate_slug(slug: str) -> str | None:
    """Validate the epic slug (kebab-case, same shape as a plan id).

    Returns an error message string when invalid, ``None`` when valid.
    The validation is load-bearing: the slug becomes a directory name under
    the orchestrator store, so a malformed value (path separators, ``..``)
    must never reach ``get_store_dir``.
    """
    try:
        validate_plan_id(slug)
    except ValueError as exc:
        return str(exc)
    return None


def _epic_root(slug: str, allow_archived: bool = False) -> Path:
    """Resolve the epic's store root directory.

    ``allow_archived`` threads straight into
    :func:`file_ops.get_store_dir`'s read-fallback: when ``True`` and the active
    ``orchestrator/{slug}`` tree is absent, the archived home
    ``archived-orchestrators/{slug}`` is resolved instead (when it exists).
    READ verbs pass ``True``; ``scaffold``, every ``queue`` WRITE form
    (``--transition``, ``--set-row``, ``--add-row``), and the ``archive`` source
    resolution stay strict (default ``False``) so a frozen archived epic is
    never mutated at the active path.
    """
    return get_store_dir(ORCHESTRATOR_STORE, slug, allow_archived=allow_archived)


def _read_ledger(slug: str, allow_archived: bool = False) -> LedgerRead:
    """Assemble the epic ledger through the layout module — the ONE read path.

    Every reader of the queue or the anchor in this script comes through here, so
    no code path opens ``status.json`` for its queue, a row file, or the anchor
    file itself. ``allow_archived`` threads into :func:`_epic_root` so READ verbs
    resolve an archived epic transparently when its active tree is absent.
    """
    return assemble_view(_epic_root(slug, allow_archived=allow_archived))


def _ledger_refusal(slug: str, ledger: LedgerRead) -> dict[str, Any] | None:
    """The error envelope for a ledger read that did not assemble, else ``None``.

    Each non-``ok`` state keeps its own error, because they owe different
    remedies (ADR-019): an absent header is ``file_not_found``; a header still in
    the monolithic layout is ``legacy_layout`` naming ``migrate-layout``, and is
    never read as an empty ledger; a header, anchor or queue directory that could
    not be read is ``ledger_unreadable`` with the evidence.
    """
    if ledger.state == LEDGER_OK:
        return None
    if ledger.state == LEDGER_ABSENT:
        return _error(slug, 'file_not_found', 'status.json not found in orchestrator store')
    if ledger.state == LEDGER_LEGACY:
        return _error(slug, **legacy_layout_error(slug))
    return _error(
        slug,
        'ledger_unreadable',
        f'the epic ledger could not be read: {ledger.detail}; nothing was written',
        detail=ledger.detail,
    )


def _read_status(slug: str, allow_archived: bool = False) -> dict[str, Any]:
    """The assembled ledger view, or ``{}`` when the ledger did not assemble.

    A convenience for the readers that only need the view and report their own
    could-not-read outcome on an empty dict. A caller that must tell the
    non-``ok`` states apart — every verb that returns an error for them — reads
    :func:`_read_ledger` and maps it through :func:`_ledger_refusal` instead, so a
    legacy ledger is refused by name rather than read as an empty one.
    """
    ledger = _read_ledger(slug, allow_archived=allow_archived)
    return dict(ledger.document) if ledger.state == LEDGER_OK else {}


def _unreadable_row_names(ledger: LedgerRead) -> list[str]:
    """The file names of every row file the assembled read could not read."""
    return [str(row.get('file', '')) for row in ledger.unreadable_rows]


def _probe_status_document(slug: str) -> dict[str, str]:
    """Classify the epic header four ways for the queue WRITE path.

    The write-side counterpart to :func:`_read_ledger`. The header is probed
    before any row file is created or mutated, because a row write under a
    header that is absent, not a JSON object, or still in the monolithic layout
    would each leave the ledger in a state no reader can interpret: a row beside
    no header, a row beside a corrupt one, or a row file beside a legacy
    ``plans[]`` that still holds the queue.

    Returns ``state`` (one of :data:`STATUS_DOC_ABSENT`,
    :data:`STATUS_DOC_NON_OBJECT`, :data:`STATUS_DOC_LEGACY` and
    :data:`STATUS_DOC_OBJECT`), ``observed_type`` (the top-level JSON type name,
    or ``unparseable`` / ``unreadable`` when no type could be read at all) and
    ``detail`` (the evidence behind the verdict, so the operator sees what is in
    the file).

    The file is read through :func:`_orchestrator_ledger.probe_header`; this
    function only maps the ledger read states onto the write-side vocabulary. An
    EMPTY object maps to :data:`STATUS_DOC_OBJECT` deliberately: ``{}`` is a
    valid, if bare, per-concern header, so a write proceeds against it.
    """
    probe = probe_header(_epic_root(slug))
    return {
        'state': _HEADER_STATE_TO_STATUS_DOC[probe.state],
        'observed_type': probe.observed_type,
        'detail': probe.detail,
    }


def _header_refusal(slug: str, probe: dict[str, str]) -> dict[str, Any] | None:
    """The error envelope a queue write returns for a header it must not write under."""
    if probe['state'] == STATUS_DOC_ABSENT:
        return _error(slug, 'file_not_found', 'status.json not found in orchestrator store')
    if probe['state'] == STATUS_DOC_LEGACY:
        return _error(slug, **legacy_layout_error(slug))
    if probe['state'] == STATUS_DOC_NON_OBJECT:
        return _error(
            slug,
            'invalid_status_document',
            f'status.json is present but is not a JSON object ({probe["detail"]}); '
            'the queue write was refused and NOTHING was written — repair the document '
            'before writing, so whatever it holds is not silently discarded',
            observed_type=probe['observed_type'],
        )
    return None


# --- plan-profile resolution -------------------------------------------------


def _plan_profiles_dir() -> Path:
    """The plan-profile document directory, resolved from this script's skill root.

    ``.../skills/plan-orchestrator/scripts/orchestrator.py`` sits beside the
    ``standards/plan-profiles/`` directory it publishes, in the source checkout
    and in a flat harness install alike, so the resolution is relative to the
    script and not to the process cwd or the epic tree.
    """
    return Path(__file__).resolve().parent.parent / 'standards' / 'plan-profiles'


def _available_plan_profiles() -> tuple[list[dict[str, str]], str]:
    """Every selectable plan-profile document, beside the directory's read state.

    ``state`` is one of ``present``, ``absent`` and ``unreadable``, so a zero
    profile count says which zero it is: an absent directory is an install
    without the document set, while an unreadable one is a failed read that must
    never be published as "no profiles". The skeleton document (``README.md``)
    describes the set rather than being a profile, so it is not a name a caller
    can select.

    A SYMLINK is never selectable: ``is_file()`` follows one, so a link planted in
    this directory could offer a file outside it as a profile. Each remaining
    entry carries its own ``document_state``, because a listable directory says
    nothing about a document's readability — a document that cannot be read is
    reported as ``unreadable`` and is never offered as a strategy a consumer can
    apply.
    """
    directory = _plan_profiles_dir()
    try:
        entries = sorted(directory.iterdir())
    except FileNotFoundError:
        return [], 'absent'
    except OSError:
        return [], 'unreadable'
    profiles: list[dict[str, str]] = []
    for entry in entries:
        if (
            not entry.is_file()
            or entry.is_symlink()
            or entry.suffix != '.md'
            or entry.name.casefold() in PLAN_PROFILE_NON_PROFILE_DOCS
        ):
            continue
        try:
            with open(entry, encoding='utf-8') as handle:
                handle.read(1)
            document_state = 'present'
        except (OSError, UnicodeDecodeError):
            document_state = 'unreadable'
        profiles.append({'name': entry.stem, 'path': str(entry), 'document_state': document_state})
    return profiles, 'present'


def _readable_profile_document(name: str, profiles: list[dict[str, str]]) -> tuple[str, str]:
    """Resolve one valid profile name to ``(document_state, path)``.

    A matching entry the listing already found unreadable is ``unreadable``, never
    ``present``: a consumer sent to a document it cannot read never sees the
    fallback this state exists to trigger.
    """
    document = next((row for row in profiles if row['name'] == name), None)
    if document is None:
        return 'missing', ''
    if document['document_state'] != 'present':
        return 'unreadable', ''
    return 'present', document['path']


def _plan_profile_state(status_doc: dict[str, Any]) -> dict[str, Any]:
    """Resolve one epic's plan-profile pointer to the document it names.

    The pointer is the ``plan_profile`` metadata entry. Three states are kept
    apart, because they owe different reports:

    - ``absent`` — no entry, or an empty string: the epic carries the default.
    - ``invalid`` — a non-string value, or text outside
      :data:`PLAN_PROFILE_NAME_RE`. The value is NOT carried into ``name`` and is
      never rendered, so a metadata write cannot inject instructions into a
      summary.
    - ``valid`` — a name-shaped pointer, resolved against the documents present.

    A pointer that names a document this install does not hold, or holds but
    cannot read, is ``unevaluated``: ``effective_profile`` is the default and
    ``falls_back_to_default`` is true — ADR-019's fallback, carried as a fact so
    no consumer substitutes it silently. ``document_state`` is ``present``,
    ``missing`` or ``unreadable``, and ``profiles_dir_state`` says whether the
    directory was listed at all: an unlistable directory never reports
    ``missing``, because absence was not observed.
    """
    metadata = status_doc.get('metadata')
    raw = metadata.get(PLAN_PROFILE_METADATA_FIELD) if isinstance(metadata, dict) else None
    if isinstance(raw, str) and raw.strip():
        candidate = raw.strip()
        pointer_state = 'valid' if PLAN_PROFILE_NAME_RE.match(candidate) else 'invalid'
        pointer = candidate if pointer_state == 'valid' else ''
    elif raw is None or (isinstance(raw, str) and not raw.strip()):
        candidate = ''
        pointer_state = 'absent'
        pointer = ''
    else:
        candidate = ''
        pointer_state = 'invalid'
        pointer = ''
    profiles, directory_state = _available_plan_profiles()
    name = pointer or DEFAULT_PLAN_PROFILE
    source = 'metadata' if pointer_state != 'absent' else 'default'
    if pointer_state == 'invalid':
        document_state, document_path = 'missing', ''
    elif directory_state == 'present':
        document_state, document_path = _readable_profile_document(name, profiles)
    elif directory_state == 'unreadable':
        document_state, document_path = 'unreadable', ''
    else:
        # An absent document directory holds no document at all, so the pointer
        # names nothing — which is a MISSING document, not an unread one.
        document_state, document_path = 'missing', ''
    effective = name if document_state == 'present' else DEFAULT_PLAN_PROFILE
    return {
        'field': PLAN_PROFILE_METADATA_FIELD,
        'profile': pointer,
        'source': source,
        'pointer_state': pointer_state,
        'name': name,
        'effective_profile': effective,
        'document_state': document_state,
        'document_present': document_state == 'present',
        'document_path': document_path,
        'falls_back_to_default': document_state != 'present',
        'profiles_dir': str(_plan_profiles_dir()),
        'profiles_dir_state': directory_state,
        'profiles_available': sorted(row['name'] for row in profiles),
    }


def cmd_profile_list(args: argparse.Namespace) -> dict[str, Any]:
    """List the plan-profile documents this install holds. A READ: writes nothing."""
    profiles, state = _available_plan_profiles()
    if state == 'unreadable':
        return {
            'status': 'error',
            'operation': 'profile-list',
            'store': ORCHESTRATOR_STORE,
            'error': 'plan_profiles_unreadable',
            'message': f'the plan-profile directory {_plan_profiles_dir()} could not be listed',
            'profiles_dir': str(_plan_profiles_dir()),
            'profiles_dir_state': state,
        }
    return {
        'status': 'success',
        'operation': 'profile-list',
        'store': ORCHESTRATOR_STORE,
        'profiles_dir': str(_plan_profiles_dir()),
        'profiles_dir_state': state,
        'default_profile': DEFAULT_PLAN_PROFILE,
        'profiles_count': len(profiles),
        'profiles': profiles,
    }


def cmd_profile_get(args: argparse.Namespace) -> dict[str, Any]:
    """Report one epic's plan-profile and the document its pointer names. A READ."""
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    ledger = _read_ledger(args.slug, allow_archived=True)
    refusal = _ledger_refusal(args.slug, ledger)
    if refusal is not None:
        return refusal
    return {
        'status': 'success',
        'operation': 'profile-get',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        **_plan_profile_state(ledger.document),
    }


def cmd_profile_set(args: argparse.Namespace) -> dict[str, Any]:
    """Set one epic's plan-profile, validated against the documents present.

    The name is validated BEFORE the epic is touched, so an unknown name writes
    nothing whatever the ledger looks like. An unlistable document directory is a
    failed read rather than an empty set, so it refuses the write too: a name
    cannot be validated against a set nobody read.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    name = (args.profile or '').strip()
    if not name or not PLAN_PROFILE_NAME_RE.match(name):
        return _error(
            args.slug,
            'invalid_plan_profile',
            '--profile names no name-shaped plan-profile; nothing was written',
            available=sorted(row['name'] for row in _available_plan_profiles()[0]),
        )
    profiles, directory_state = _available_plan_profiles()
    if directory_state == 'unreadable':
        return _error(
            args.slug,
            'plan_profiles_unreadable',
            f'the plan-profile directory {_plan_profiles_dir()} could not be listed, so '
            f"'{name}' cannot be validated against it; nothing was written",
            profiles_dir=str(_plan_profiles_dir()),
        )
    available = sorted(row['name'] for row in profiles)
    document_state, document_path = _readable_profile_document(name, profiles)
    if document_state == 'missing':
        return _error(
            args.slug,
            'unknown_plan_profile',
            f"no plan-profile document named '{name}' is present; nothing was written",
            available=available,
        )
    if document_state == 'unreadable':
        return _error(
            args.slug,
            'plan_profile_document_unreadable',
            f"the plan-profile document named '{name}' could not be read, so it cannot be "
            'validated as a strategy; nothing was written',
            available=available,
        )
    probe = _probe_status_document(args.slug)
    refusal = _header_refusal(args.slug, probe)
    if refusal is not None:
        return refusal
    _header_state, header, _detail = read_header(_epic_root(args.slug))
    existing_metadata = header.get('metadata')
    if existing_metadata is not None and not isinstance(existing_metadata, dict):
        return _error(
            args.slug,
            'metadata_not_an_object',
            'status.json carries a metadata entry that is not a JSON object; writing the '
            'profile would replace it, so nothing was written',
        )
    outcome = set_metadata_field(_epic_root(args.slug), PLAN_PROFILE_METADATA_FIELD, name)
    if outcome.get('legacy'):
        return _error(args.slug, **legacy_layout_error(args.slug))
    result: dict[str, Any] = {
        'status': 'success',
        'operation': 'profile-set',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'field': PLAN_PROFILE_METADATA_FIELD,
        'profile': name,
        'document_path': document_path,
    }
    if outcome.get('previous') is not None:
        result['previous_value'] = outcome['previous']
    return result


def _set_row_field(row: dict[str, Any], field: str, value: str) -> dict[str, Any]:
    """Set one field of a plan row, returning the previous and new values."""
    previous = row.get(field, '')
    row[field] = value
    return {'previous': previous, 'new': value}


def _mutate_plan_row(slug: str, plan_id: str, apply: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
    """Apply ``apply`` to one queue row inside that row file's own critical section.

    The row-LOCATING write path for the plan queue: ``--transition`` and
    ``--set-row`` route through here. It is a one-row-file operation through the
    ledger module's :func:`_orchestrator_ledger.mutate_row`, which runs the
    shared ``O_EXCL``-guarded read-modify-write over ``queue/{plan_id}.json``
    alone — so a concurrent session stamping a DIFFERENT row writes a different
    file and cannot collide with this one at all, and one stamping the same row
    is serialized rather than clobbered. No write stamps a shared ``updated``
    field: a stamp every write restamps is the collision line the per-concern
    layout exists to remove.

    Returns the module's outcome dict, carrying exactly one of ``result`` (the
    value ``apply`` returned for the located row), ``invalid_id`` (the id does
    not match the plan-id grammar), ``available_plans`` (no row file exists for
    the id; every readable row id in queue order) or ``unreadable`` (the row file
    exists but could not be read, so it was refused rather than overwritten).
    """
    return mutate_row(_epic_root(slug), plan_id, apply)


def _append_plan_row(slug: str, row: dict[str, Any]) -> dict[str, Any]:
    """Stage one row as ONE new row file, created atomically.

    The append counterpart to :func:`_mutate_plan_row`, routed through the ledger
    module's :func:`_orchestrator_ledger.create_row`. Staging a plan creates
    ``queue/{PLAN-ID}.json`` and touches no other row, so two sessions staging
    two DIFFERENT plans write two different files and both land — on one machine
    and across machines alike.

    The check-then-act window the staging opens (the id and slug checks, then the
    create) is closed by the module, per the TOCTOU / check-then-act menu in
    ``ref-code-quality/standards/code-organization.md``: a duplicate ID is refused
    by the atomic exclusive publish of the row file itself, and the duplicate-slug
    scan, the ``seq`` allocation and the publish share one critical section scoped
    to the queue. The epic-slug refusal is decided before any lock, because its
    verdict depends on nothing in the queue.

    Returns the module's outcome dict, carrying exactly one of ``row`` (the row
    written, ``seq`` included), ``invalid_id``, ``epic_slug``, ``duplicate`` (the
    already-queued row bearing that id), ``duplicate_slug`` (the already-queued
    row bearing that slug) or ``queue_unlistable`` (the queue directory could not
    be listed, so the slug check could not run and nothing was written).
    """
    return create_row(_epic_root(slug), row, epic_slug=slug)


def _spec_presence(root: Path, plan_id: str) -> dict[str, Any]:
    """Probe whether ``plan_id``'s staged spec exists, in three values.

    Reports one of :data:`SPEC_PRESENCE_PRESENT`, :data:`SPEC_PRESENCE_ABSENT`
    and :data:`SPEC_PRESENCE_UNLISTABLE`, plus the evidence behind it: the
    directory that was probed, the spec that matched, and the error that stopped
    the probe. The three states are held apart because two of them are
    zeros that mean opposite things — ``absent`` is a MEASURED negative (the
    directory was listed and holds no spec for this id, which is a staging gap
    the caller closes by writing one), while ``unlistable`` is NO OBSERVATION
    (the directory could not be read, so nothing is known either way). Folding
    the second into the first would publish an unmeasured tree as a confidently
    empty one, which is the reading ADR-019 exists to forbid.

    The match reuses :data:`SPEC_GLOB` and :func:`_spec_matches_row` — the
    module's existing corpus enumeration pattern and its existing row-to-spec
    matcher — rather than hand-rolling a ``{plan_id}-*.md`` pattern here. That
    matters beyond tidiness: the shared matcher carries the load-bearing hyphen
    rule that stops ``PLAN-1`` from claiming ``PLAN-10-foo.md``, and a second
    pattern written here would reintroduce exactly that bug.

    The listing goes through :meth:`Path.iterdir` and NOT through
    :meth:`Path.glob`, even though :func:`_spec_paths` uses the latter. ``glob``
    swallows a :class:`PermissionError` internally and yields nothing, so an
    unreadable directory would come back through it as an empty listing —
    indistinguishable from a readable directory holding no spec, and reported as
    ``absent``. That is precisely the fold this probe exists to avoid, so the
    listing is done with the call that RAISES and the two failures are separated
    here: a missing directory is a derived ``absent``, and every other
    :class:`OSError` is ``unlistable``.

    The probe never blocks the append and never fails it — a plan is routinely
    queued before its spec is written, so the verdict RIDES the payload as a
    reported fact rather than gating the row.
    """
    plans_dir = root / PLANS_SUBDIR
    verdict: dict[str, Any] = {
        'spec_presence': SPEC_PRESENCE_ABSENT,
        'spec': '',
        'spec_probed_dir': str(plans_dir),
        'spec_probe_error': '',
        'spec_absent_warning': '',
    }
    try:
        listed = sorted(path for path in plans_dir.iterdir() if path.match(SPEC_GLOB) and path.is_file())
    except FileNotFoundError:
        # A derived absence: the directory that would hold the spec does not
        # exist, so it holds no spec for any id. The warning names the directory
        # the zero was derived from rather than asserting a bare absence.
        verdict['spec_absent_warning'] = f'no spec staged for {plan_id}: {plans_dir} does not exist'
        return verdict
    except OSError as exc:
        # Something occupies the path but could not be walked (permissions, not
        # a directory, I/O). Nothing was observed, so no absence may be claimed.
        verdict['spec_presence'] = SPEC_PRESENCE_UNLISTABLE
        verdict['spec_probe_error'] = str(exc)
        return verdict
    match = next((path for path in listed if _spec_matches_row(path, plan_id)), None)
    if match is None:
        verdict['spec_absent_warning'] = (
            f'no spec staged for {plan_id}: {plans_dir} holds {len(listed)} spec(s), none matching'
        )
        return verdict
    verdict['spec_presence'] = SPEC_PRESENCE_PRESENT
    verdict['spec'] = match.name
    return verdict


def cmd_scaffold(args: argparse.Namespace) -> dict[str, Any]:
    """Create the ``.plan/orchestrator/{slug}/`` directory tree.

    Idempotent: existing directories are left untouched, re-running against
    an already-scaffolded epic succeeds and reports ``already_existed: true``.
    Does NOT create ``status.json`` — that is
    ``manage-status create --store orchestrator``'s job.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    root = _epic_root(args.slug)
    already_existed = root.is_dir()
    root.mkdir(parents=True, exist_ok=True)
    for sub in EPIC_SUBDIRS:
        (root / sub).mkdir(exist_ok=True)
    return {
        'status': 'success',
        'operation': 'scaffold',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'root': str(root),
        'already_existed': already_existed,
        'directories': list(EPIC_SUBDIRS),
    }


def cmd_resolve_path(args: argparse.Namespace) -> dict[str, Any]:
    """Publish where the orchestrator store seam places one epic, creating no epic tree.

    The LLM verb workflows author the epic's narrative documents with the
    Read/Write/Edit tools, and a tool call is not a Python seam: a cwd-relative
    ``.plan/orchestrator/{slug}/`` path lands on whichever checkout the session
    runs in, which with ``orchestrator.use_worktree`` on is NOT the checkout the
    store lives in. This verb is the one sanctioned source of the physical
    location, so it composes on the seam — :func:`_epic_root`,
    :func:`get_archived_orchestrator_dir` and :func:`get_orchestrator_store_root`
    — and never re-derives a path.

    ``epic_dir`` is the active tree when it exists, else the archived tree when
    only that exists (``archived: true``), else the would-be active path with
    ``exists: false`` so ``init`` and the ``lessons`` absent branch can address
    the tree ``scaffold`` is about to create. ``store_checkout`` is the root of the
    checkout holding the store — the shared ledger worktree with the knob on, the
    current checkout with it off — and is the one ``git -C`` target for every
    ledger git operation.

    The slug is validated before the seam is touched, so an unsafe slug is
    refused with ``invalid_slug`` before any git side effect. A seam refusal
    (:class:`OrchestratorStoreUnavailable`) is deliberately not caught: it
    renders through ``safe_main`` as the typed ``status: error`` with exit 0.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    active = _epic_root(args.slug)
    archived_dir = get_archived_orchestrator_dir(args.slug)
    if active.is_dir():
        epic_dir, exists, archived = active, True, False
    elif archived_dir.is_dir():
        epic_dir, exists, archived = archived_dir, True, True
    else:
        epic_dir, exists, archived = active, False, False
    return {
        'status': 'success',
        'operation': 'resolve-path',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'epic_dir': str(epic_dir),
        'exists': exists,
        'archived': archived,
        'store_checkout': str(get_orchestrator_store_root().parent),
        'use_worktree': orchestrator_use_worktree(),
    }


def _queue_add_row(args: argparse.Namespace) -> dict[str, Any]:
    """Append one plan row, reporting it with its spec-presence verdict.

    The ``--add-row`` branch of :func:`cmd_queue`, split out so each write form
    reads as one path instead of three interleaved branches of one body.

    The opening guard discriminates the header FOUR ways through
    :func:`_probe_status_document` and refuses — writing nothing — every state a
    row file must not be created under:

    - ABSENT — ``file_not_found``: a row beside no header belongs to no epic.
    - PRESENT but not a JSON object — ``invalid_status_document``, with the
      observed type named.
    - still in the monolithic layout — ``legacy_layout``, naming
      ``migrate-layout``: a row file staged beside a legacy ``plans[]`` would
      split one queue across two representations.
    - a per-concern header, INCLUDING the empty document ``{}`` — proceed.

    The guard is deliberately NOT the duplicate check: that is the ledger
    module's atomic create inside :func:`_append_plan_row`, because a duplicate
    decided from a pre-create snapshot could be overtaken by a competing session
    between the read and the write. Its outcome is discriminated key by key; the
    slug refusals (``duplicate_slug``, ``epic_slug``) use the ``invalid_field``
    family, and every refusal writes NOTHING.
    """
    refusal = _header_refusal(args.slug, _probe_status_document(args.slug))
    if refusal is not None:
        return refusal
    # Seeded from the declared field tuple so the row's key ORDER is the declared
    # order, and the three result fields start empty: a staged row has landed
    # nothing yet. ``seq`` is allocated by the ledger module at create time.
    row: dict[str, Any] = dict.fromkeys(ADD_ROW_SEED_FIELDS, '')
    row['id'] = args.add_row
    row['slug'] = args.slug_value
    row['workstream'] = args.workstream
    row['status'] = args.status if args.status is not None else ADD_ROW_DEFAULT_STATUS
    # ``lane`` is not a result field, so it is seeded at creation rather than
    # left empty: a row with no lane would read as the default, but writing the
    # default explicitly makes the row's lane visible in the queue view instead
    # of implied. ``getattr`` covers a programmatic caller's namespace that
    # carries no ``--lane`` flag.
    row['lane'] = getattr(args, 'lane', None) or LANE_PLAN_MARSHALL
    outcome = _append_plan_row(args.slug, row)
    if 'invalid_id' in outcome:
        return _error(
            args.slug,
            'invalid_plan_id',
            f'--add-row must be a plan id ({PLAN_ID_SEGMENT}), got: {args.add_row}',
        )
    if 'queue_unlistable' in outcome:
        return _error(
            args.slug,
            'ledger_unreadable',
            f'the queue directory could not be listed ({outcome["queue_unlistable"]}), so the '
            'duplicate-slug check could not run; the row was refused and NOTHING was written',
            detail=str(outcome['queue_unlistable']),
        )
    if 'archive_unlistable' in outcome:
        return _error(
            args.slug,
            'ledger_unreadable',
            f'the queue archive directory could not be listed ({outcome["archive_unlistable"]}), so the '
            'archived-id and archived-slug checks could not run; the row was refused and NOTHING was written',
            detail=str(outcome['archive_unlistable']),
        )
    if 'archived_id' in outcome:
        archived = outcome['archived_id']
        return _error(
            args.slug,
            'plan_id_archived',
            f'plan {args.add_row!r} was staged and archived, so its id is taken; the row was refused and '
            'NOTHING was written — a new plan takes a fresh id, and an archived one is re-opened with '
            f'`--restore --plan-id {args.add_row}`',
            archived_path=str(archived_row_path(_epic_root(args.slug), args.add_row)),
            archived_status=str(archived.get('status', '')),
        )
    if 'archived_slug' in outcome:
        archived = outcome['archived_slug']
        return _error(
            args.slug,
            'plan_slug_archived',
            f'plan slug {args.slug_value!r} was used by the archived plan {archived.get("id", "")!r}, so it '
            'is taken; the row was refused and NOTHING was written — use a plan-short slug unique across '
            'the live queue AND its archive',
            archived_plan=str(archived.get('id', '')),
            archived_status=str(archived.get('status', '')),
        )
    if 'duplicate_slug' in outcome:
        duplicate = outcome['duplicate_slug']
        return _error(
            args.slug,
            'invalid_field',
            f'plan slug {args.slug_value!r} duplicates queued plan '
            f'{duplicate.get("id", "")!r}; the row was refused and NOTHING was written — '
            'use a plan-short slug unique within the queue, never the epic slug',
            existing_plan=str(duplicate.get('id', '')),
            existing_status=str(duplicate.get('status', '')),
        )
    if 'epic_slug' in outcome:
        return _error(
            args.slug,
            'invalid_field',
            f'plan slug {args.slug_value!r} equals the epic slug; the row was refused and '
            'NOTHING was written — the slug field carries the plan short slug, '
            'unique within the queue, never the epic slug',
            epic_slug=str(outcome['epic_slug']),
        )
    if 'row' not in outcome:
        duplicate = outcome['duplicate']
        return _error(
            args.slug,
            'duplicate_plan_id',
            f'plan {args.add_row!r} is already queued; use --transition or --set-row to update the existing row',
            existing_status=str(duplicate.get('status', '')),
        )
    return {
        'status': 'success',
        'operation': 'queue-add-row',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'plan': args.add_row,
        'row': outcome['row'],
        **_spec_presence(_epic_root(args.slug), args.add_row),
    }


def cmd_queue(args: argparse.Namespace) -> dict[str, Any]:
    """Read the plan queue, transition a status, set a row field, or append a row.

    Four-way surface over the queue's row files (``queue/{PLAN-ID}.json``):

    - **read** (no write flags): returns ``phase``, ``resume_anchor``, and the
      full queue as ``plans`` in ``(seq, id)`` order, plus every row file that
      could not be read (``unreadable_rows``) so an unread row is never mistaken
      for an absent one.
    - **transition** (``--transition PLAN-NN --status X``): sets that plan's
      ``status``. ``X`` must be a member of :data:`VALID_STATUS_VOCABULARY`;
      any other token is refused with ``invalid_field`` and nothing is written.
    - **set-row** (``--set-row PLAN-NN --field F --value V``): sets one result
      field of that plan's row, where ``F`` is one of :data:`PLAN_ROW_FIELDS`.
      This is the sanctioned way to stamp a landing (``pr``, ``landing``,
      ``plan_marshall_plan_id``), and it writes that one row file only.
    - **add-row** (``--add-row PLAN-NN --slug-value SLUG --workstream WS-NN
      [--status X]``): stages ONE new row file seeded with
      :data:`ADD_ROW_SEED_FIELDS`, defaulting its status to
      :data:`ADD_ROW_DEFAULT_STATUS` and allocating its ``seq``. A duplicate id
      is refused by the atomic create with ``duplicate_plan_id``.

    The three write forms are mutually exclusive and each must be supplied
    complete. Every write form probes the header first and refuses — writing
    nothing — a header that is absent, not a JSON object, or still in the
    monolithic layout (``legacy_layout``). ``--transition`` and ``--set-row`` then
    go through :func:`_mutate_plan_row`, which LOCATES a row file, and
    ``--add-row`` through :func:`_append_plan_row`, which CREATES one.

    ``--status`` is shared between two forms and its obligation differs by form:
    it is REQUIRED with ``--transition`` (a transition with no target status is
    meaningless) and OPTIONAL with ``--add-row`` (an appended row defaults to
    ``staged``). It therefore no longer marks the transition form on its own,
    which is why the transition/status pairing below is conditional on
    ``--add-row`` being absent rather than unconditional.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    set_row_args = (args.set_row, args.field, args.value)
    add_row_args = (args.add_row, args.slug_value, args.workstream)
    set_row_given = any(arg is not None for arg in set_row_args)
    add_row_given = any(arg is not None for arg in add_row_args)
    # ``--status`` names the transition form ONLY when --add-row is absent,
    # because the append form legitimately carries it as the seed status. Without
    # that carve-out every `--add-row ... --status X` call would read as two
    # write forms at once and be rejected by the mutual-exclusion guard below.
    transition_given = args.transition is not None or (args.status is not None and not add_row_given)
    if sum((transition_given, set_row_given, add_row_given)) > 1:
        return _error(
            args.slug,
            'wrong_parameters',
            '--transition/--status, --set-row/--field/--value and '
            '--add-row/--slug-value/--workstream are mutually exclusive',
        )
    if set_row_given and not all(arg is not None for arg in set_row_args):
        return _error(
            args.slug,
            'wrong_parameters',
            '--set-row, --field and --value must be supplied together',
        )
    if add_row_given and not all(arg is not None for arg in add_row_args):
        return _error(
            args.slug,
            'wrong_parameters',
            '--add-row, --slug-value and --workstream must be supplied together',
        )
    if not add_row_given and (args.transition is None) != (args.status is None):
        return _error(
            args.slug,
            'wrong_parameters',
            '--transition and --status must be supplied together',
        )
    if set_row_given and args.field not in PLAN_ROW_FIELDS:
        return _error(
            args.slug,
            'invalid_field',
            f'--field must be one of {sorted(PLAN_ROW_FIELDS)}, got: {args.field}',
        )
    if args.status is not None and args.status not in VALID_STATUS_VOCABULARY:
        return _error(
            args.slug,
            'invalid_field',
            f'--status must be one of {sorted(VALID_STATUS_VOCABULARY)}, got: {args.status}',
        )
    # The lane vocabulary is validated on BOTH carriers: the append form's seed
    # and the set-row form's value. A lane outside the vocabulary would make the
    # row's emit branch and its landing correlation unreadable, so it is refused
    # with nothing written. ``getattr`` because ``--lane`` reaches this handler
    # through the ``queue`` parser's namespace, while a programmatic caller
    # (tests, an embedded call) may build a namespace without it; an absent flag
    # means "unstated", never an invalid value.
    lane_arg = getattr(args, 'lane', None)
    # ``--lane`` SEEDS a row. On any other form it would be silently ignored,
    # which reads as "the lane was set" — so it is refused as a parameter error,
    # and the message names the form that does change an existing row's lane.
    if lane_arg is not None and not add_row_given:
        return _error(
            args.slug,
            'wrong_parameters',
            '--lane seeds an appended row and is accepted with --add-row only; '
            'use --set-row --field lane to change an existing row',
        )
    lane_value = lane_arg if add_row_given else (args.value if set_row_given and args.field == 'lane' else None)
    if lane_value is not None and lane_value not in VALID_LANE_VOCABULARY:
        return _error(
            args.slug,
            'invalid_field',
            f'--lane must be one of {sorted(VALID_LANE_VOCABULARY)}, got: {lane_value}',
        )
    if add_row_given and not _ADD_ROW_PLAN_ID_RE.match(args.add_row):
        return _error(
            args.slug,
            'invalid_plan_id',
            f'--add-row must be a plan id ({PLAN_ID_SEGMENT}), got: {args.add_row}',
        )
    if add_row_given:
        return _queue_add_row(args)
    # Read-path resolves an archived epic transparently; every write-path stays
    # strict so an archived epic is never mutated at the active path.
    is_read = not set_row_given and not transition_given
    if is_read:
        ledger = _read_ledger(args.slug, allow_archived=True)
        refusal = _ledger_refusal(args.slug, ledger)
        if refusal is not None:
            return refusal
        view = ledger.document
        unreadable = _unreadable_row_names(ledger)
        return {
            'status': 'success',
            'operation': 'queue',
            'slug': args.slug,
            'store': ORCHESTRATOR_STORE,
            'phase': view.get('phase', ''),
            'resume_anchor': view.get('resume_anchor', ''),
            'plans': view.get('plans', []),
            'unreadable_row_count': len(unreadable),
            'unreadable_rows': unreadable,
        }
    refusal = _header_refusal(args.slug, _probe_status_document(args.slug))
    if refusal is not None:
        return refusal
    plan_id = args.set_row if set_row_given else args.transition
    field = args.field if set_row_given else 'status'
    value = args.value if set_row_given else args.status
    outcome = _mutate_plan_row(args.slug, plan_id, lambda row: _set_row_field(row, field, value))
    if 'unreadable' in outcome:
        return _error(
            args.slug,
            'row_unreadable',
            f'the row file of plan {plan_id!r} could not be read ({outcome["unreadable"]}); '
            'it was refused rather than overwritten and NOTHING was written',
            plan=plan_id,
            detail=str(outcome['unreadable']),
        )
    if 'archived' in outcome:
        return _error(
            args.slug,
            'plan_archived',
            f'plan {plan_id!r} is archived, so its row is not in the live queue and a mutation of it is '
            f'refused; the row lives at {outcome["archived"]} — bring the pair back with '
            f'`orchestrator archive-plan --slug {args.slug} --restore --plan-id {plan_id}` first',
            plan=plan_id,
            archived_path=str(outcome['archived']),
            restore_argv=['archive-plan', '--slug', args.slug, '--restore', '--plan-id', plan_id],
        )
    if 'result' not in outcome:
        return _error(
            args.slug,
            'plan_not_found',
            f'plan {plan_id!r} not found in the queue',
            available_plans=outcome.get(
                'available_plans', [str(row.get('id', '')) for row in read_rows(_epic_root(args.slug)).rows]
            ),
        )
    result = outcome['result']
    if set_row_given:
        return {
            'status': 'success',
            'operation': 'queue-set-row',
            'slug': args.slug,
            'store': ORCHESTRATOR_STORE,
            'plan': plan_id,
            'field': field,
            'previous_value': result['previous'],
            'new_value': result['new'],
        }
    return {
        'status': 'success',
        'operation': 'queue-transition',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'plan': plan_id,
        'previous_status': result['previous'],
        'new_status': result['new'],
    }


def _format_plan_line(plan: dict[str, Any]) -> str:
    """Render one plan as a summary line, appending the non-empty link fields.

    A row whose status is in :data:`SHIPPED_PLAN_STATUSES` and that is missing
    any of :data:`SHIPPED_REQUIRED_FIELDS` also carries a deterministic ASCII
    gap marker — ``(!) missing: pr, landing`` — naming the absent fields in that
    fixed order. The marker is a SHIPPED-status signal, not a general emptiness
    signal and not a terminal-status one: a staged or running row with empty
    links is mid-flight, not incomplete, and a
    :data:`CLOSED_UNSHIPPED_PLAN_STATUSES` row never had a PR or a landing record
    to point at — marking either would report a gap that cannot exist. A
    fully-stamped shipped row also renders no marker, so correct data renders
    exactly as it did before the marker existed.
    """
    parts = [f'{plan.get("id", "?")} ({plan.get("workstream", "?")})']
    if plan.get('plan_marshall_plan_id'):
        parts.append(f'plan={plan["plan_marshall_plan_id"]}')
    if plan.get('pr'):
        parts.append(f'PR {plan["pr"]}')
    if plan.get('landing'):
        parts.append(f'landing={plan["landing"]}')
    if plan.get('status') in SHIPPED_PLAN_STATUSES:
        missing = [field for field in SHIPPED_REQUIRED_FIELDS if not plan.get(field)]
        if missing:
            parts.append(f'(!) missing: {", ".join(missing)}')
    return ' — '.join(parts)


def _format_plan_profile_line(plan_profile: dict[str, Any]) -> str:
    """Render the epic's plan-profile line for the START-HERE block.

    Only a grammar-valid name is ever interpolated; a malformed pointer never
    reaches this rendering, because ``_plan_profile_state`` refuses to carry it
    as ``name``. A pointer naming no readable document is presented with the
    fallback it actually gets (ADR-019): the line names the profile the epic
    records, says its document is missing or unreadable, and states the effective
    profile, so a silent substitution can never be read from the rendering.
    """
    name = plan_profile.get('name', '')
    if plan_profile.get('document_state') == 'present':
        return f'**Plan profile**: {name}'
    return (
        f'**Plan profile**: {name} (document {plan_profile.get("document_state", "unknown")} '
        f'— unevaluated, effective profile {plan_profile.get("effective_profile", DEFAULT_PLAN_PROFILE)})'
    )


def _format_inbox_line(counts: InboxCounts) -> str:
    """Render the derived inbox line for the START-HERE block.

    Kept a separate line from ``**Resume anchor**`` on purpose: the anchor is
    the operator's prose and the inbox line is the live filesystem count, so a
    stale narrative count sits VISIBLY BESIDE the derived one instead of
    outranking it. An absent ``inbox/`` renders that fact explicitly rather
    than rendering ``0 queued`` — the same *which zero is this* rule
    ``inbox list``'s ``inbox_state`` enforces.
    """
    if not counts.present:
        return '**Inbox (derived)**: no inbox directory (nothing to drain from)'
    return f'**Inbox (derived)**: {counts.queued} queued, {counts.archived} archived'


def _ordered_plans(view: dict[str, Any]) -> list[dict[str, Any]]:
    """The view's queue rows, mapping rows only, in ``(seq, id)`` order.

    The assembled view already arrives in this order; the renderers re-sort
    anyway so their output is a function of the rows alone, never of the order a
    caller happened to hand them in.
    """
    plans = view.get('plans', [])
    rows = [row for row in plans if isinstance(row, dict)] if isinstance(plans, list) else []
    return sorted(rows, key=queue_order_key)


def _archived_counts(root: Path) -> dict[str, Any]:
    """Count what the epic has archived, for the START-HERE block's archived line.

    Three counts, each over its own directory: the relocated queue rows, the
    relocated plan specs, and the relocated workstream charters. An archive
    directory that cannot be listed is reported as ``None`` for that population,
    never as a measured zero — an unreadable archive is not an empty one.
    """
    archived_rows = read_archived_rows(root)
    rows: int | None = None
    unreadable_rows = 0
    if archived_rows.state != QUEUE_UNLISTABLE:
        # The row population is every row FILE: a file that could not be decoded
        # is still an archived row, and its undecodability rides beside the count
        # rather than being reported as an absent row.
        rows = len(archived_rows.rows) + len(archived_rows.unreadable_rows)
        unreadable_rows = len(archived_rows.unreadable_rows)
    charters_dir = root / WORKSTREAMS_SUBDIR / WORKSTREAMS_ARCHIVE_SUBDIR
    try:
        charters: int | None = len(
            [path for path in charters_dir.iterdir() if path.match(WORKSTREAM_GLOB) and path.is_file()]
        )
    except FileNotFoundError:
        charters = 0
    except OSError:
        charters = None
    return {
        'rows': rows,
        'unreadable_rows': unreadable_rows,
        'files': _archived_spec_count(root),
        'charters': charters,
    }


def _format_archived_line(archived: dict[str, Any]) -> str:
    """Render the archived populations as ONE deterministic START-HERE line.

    Written as ``{n} rows in queue/archive/`` deliberately: "in" scopes the count
    claim to that sub-population, which is what keeps ``_count_divergences`` from
    comparing it against the whole-epic row derivation.
    """
    rows = archived.get('rows')
    files = archived.get('files')
    charters = archived.get('charters')
    rows_text = 'unreadable rows in queue/archive/' if rows is None else f'{rows} rows in queue/archive/'
    unreadable = int(archived.get('unreadable_rows') or 0)
    if rows is not None and unreadable:
        rows_text += f' ({unreadable} unreadable)'
    files_text = 'unreadable files in plans/archive/' if files is None else f'{files} files in plans/archive/'
    charters_text = (
        'unreadable charters in workstreams/archive/'
        if charters is None
        else f'{charters} charters in workstreams/archive/'
    )
    return f'**Archived**: {rows_text}, {files_text} and {charters_text}'


def _build_summary(
    status_doc: dict[str, Any],
    counts: InboxCounts | None = None,
    started: list[dict[str, str]] | None = None,
    archived: dict[str, Any] | None = None,
    plan_profile: dict[str, Any] | None = None,
) -> str:
    """Build the START-HERE markdown block, derived purely from the ledger view.

    Renders the resume anchor, the epic phase, the running/parked plans, the
    staged queue (in ``(seq, id)`` order), and a residual per-status listing for
    every other status value — so no plan is ever invisible in the summary.

    Terminal rows that are missing a result link carry the gap marker
    :func:`_format_plan_line` appends, so an unreconciled landing is visible in
    the generated block rather than only in the raw row file.

    ``resume_anchor`` is rendered VERBATIM. The fix for a narrative count that
    has gone stale is derivation beside the prose (the
    :func:`_format_inbox_line` line), never silent rewriting of what the
    operator wrote.

    Args:
        status_doc: The epic's assembled ledger view — the machine authority.
        counts: The filesystem-derived inbox tallies from :func:`inbox_counts`,
            rendered as the derived inbox line when supplied. The committed
            ``queue-view.md`` omits it (``None``): the view renders from the
            ledger alone, so an inbox drain — which is not a queue change —
            never makes the committed view stale. ``resume-summary`` supplies
            the live counts for its own read.
        started: The ``staged`` runbook rows whose lane worktree already exists
            (:func:`_started_not_transitioned`), rendered as a marker on their
            queue line. Filesystem-derived like ``counts``, so the committed view
            omits it (``None``) and only ``resume-summary`` supplies it.
    """
    plans = _ordered_plans(status_doc)
    lines = [
        f'**Resume anchor**: {status_doc.get("resume_anchor") or "(not set)"}',
        f'**Phase**: {status_doc.get("phase", "")}',
    ]
    if plan_profile is not None:
        lines.append(_format_plan_profile_line(plan_profile))
    if counts is not None:
        lines.append(_format_inbox_line(counts))
    if archived is not None:
        lines.append(_format_archived_line(archived))
    running = [p for p in plans if p.get('status') == 'running']
    parked = [p for p in plans if p.get('status') == 'parked']
    staged = [p for p in plans if p.get('status') == 'staged']
    other = [p for p in plans if p.get('status') not in ('running', 'parked', 'staged')]
    for label, group in (('Running', running), ('Parked', parked)):
        if group:
            lines.append(f'**{label}**:')
            lines.extend(f'- {_format_plan_line(plan)}' for plan in group)
    lines.append('**Queue** (staged, in order):')
    if staged:
        started_ids = {row['id'] for row in (started or [])}
        lines.extend(
            f'{position}. {_format_plan_line(plan)}'
            + (f' — {STARTED_NOT_TRANSITIONED}' if str(plan.get('id', '')) in started_ids else '')
            for position, plan in enumerate(staged, start=1)
        )
    else:
        lines.append('- (empty)')
    for plan in other:
        lines.append(f'- {_format_plan_line(plan)} — status: {plan.get("status", "")}')
    return '\n'.join(lines)


def _derive_counts(status_doc: dict[str, Any]) -> dict[str, int]:
    """Re-derive, from ``status.json``, every count a rendered block can claim."""
    raw_plans = status_doc.get('plans', [])
    plans = [plan for plan in raw_plans if isinstance(plan, dict)] if isinstance(raw_plans, list) else []
    tally = Counter(str(plan.get('status', '')) for plan in plans)
    derived = {'rows': len(plans), 'plans': len(plans)}
    for noun in COUNT_CLAIM_NOUNS:
        if noun not in derived:
            derived[noun] = tally.get(noun, 0)
    return derived


def _claim_key(noun: str) -> str:
    """Normalize a claim noun to its derivation key (``row``/``rows`` collapse)."""
    lowered = noun.lower()
    if lowered in ('row', 'rows'):
        return 'rows'
    if lowered in ('plan', 'plans'):
        return 'plans'
    return lowered


def _shared_slug_rows(status_doc: dict[str, Any]) -> tuple[list[dict[str, Any]], int, str]:
    """Report queued rows sharing one slug, by exact string equality.

    Scans every queued row with no shape filter and groups by the ``slug``
    value using the same exact-equality comparison the queue-write
    duplicate-slug lint uses — no second divergent comparison lives here.
    Each finding names the shared value plus the row identities carrying it
    (``{slug, plans, count}``), so a future slug mis-fill is reported rather
    than rendered into agreement.

    Returns ``(findings, slugs_scanned, state)`` so a zero states which zero
    it is. An unscannable queue (a present-but-non-list ``plans`` value)
    resolves to ``indeterminate``, never to a checked negative, per ADR-019.
    REPORTS only — the caller never rewrites the block.
    """
    plans = status_doc.get('plans', [])
    if not isinstance(plans, list):
        return [], 0, 'indeterminate'
    by_slug: dict[Any, list[str]] = {}
    scanned = 0
    for row in plans:
        if not isinstance(row, dict):
            continue
        scanned += 1
        slug_value = row.get('slug', '')
        if not isinstance(slug_value, str):
            return [], 0, 'indeterminate'
        by_slug.setdefault(slug_value, []).append(str(row.get('id', '')))
    findings = [
        {'slug': slug_value, 'plans': ids, 'count': len(ids)}
        for slug_value, ids in sorted(by_slug.items(), key=lambda item: str(item[0]))
        if len(ids) > 1
    ]
    return findings, scanned, 'measured'


def _count_divergences(summary: str, status_doc: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    """Compare every count the RENDERED block claims against its derivation.

    Runs on the rendering rather than on the inputs, because in every recorded
    divergence the inputs were individually fine and the rendering combined them
    wrongly — a narrated anchor sentence and the generator's own enumeration
    disagreeing inside one emission.

    Returns ``(divergences, claims_scanned)`` so a zero divergence count always
    rides with the population it was computed over.
    """
    derived = _derive_counts(status_doc)
    divergences: list[dict[str, Any]] = []
    scanned = 0
    for match in _COUNT_CLAIM_RE.finditer(summary):
        if _SCOPED_CLAIM_RE.match(match.group('tail')):
            continue
        scanned += 1
        key = _claim_key(match.group('noun'))
        narrated = int(match.group('value'))
        if narrated != derived[key]:
            divergences.append(
                {
                    'claim': f'{match.group("value")} {match.group("noun")}',
                    'narrated': narrated,
                    'derived': derived[key],
                }
            )
    return divergences, scanned


def _rendering_contradictions(summary: str) -> tuple[list[dict[str, Any]], int]:
    """Detect mutually-exclusive claims INSIDE one rendering.

    Two ``R = N of M`` claims sharing a denominator but disagreeing on the
    numerator cannot both hold, yet each is individually plausible — so the
    contradiction exists only in the rendering as a whole. Both claim sites are
    named, in the order they appear.

    Returns ``(contradictions, claims_scanned)``.
    """
    claims: list[tuple[int, int, str]] = [
        (int(match.group('denominator')), int(match.group('numerator')), match.group(0).strip())
        for match in _RATIO_CLAIM_RE.finditer(summary)
    ]
    contradictions: list[dict[str, Any]] = []
    for index, (denominator, numerator, text) in enumerate(claims):
        for other_denominator, other_numerator, other_text in claims[index + 1 :]:
            if denominator == other_denominator and numerator != other_numerator:
                contradictions.append(
                    {
                        'denominator': denominator,
                        'left': text,
                        'right': other_text,
                    }
                )
    return contradictions, len(claims)


# --- bypass-enforcement registry (PLAN-08 D4) ---------------------------------

#: Where a bypass's enforcement point lives. ``in_epic`` means this epic's own
#: queue/instrumentation machinery — the row ships a working gate here.
#: ``out_of_epic`` means plan-lifecycle core — the row ships a specified
#: proposal routed to its owner, never a wording.
BYPASS_SCOPE_IN_EPIC = 'in_epic'
BYPASS_SCOPE_OUT_OF_EPIC = 'out_of_epic'
BYPASS_SCOPES = (BYPASS_SCOPE_IN_EPIC, BYPASS_SCOPE_OUT_OF_EPIC)

#: What the enforcement point does to the bypass shape. In-epic rows refuse
#: (at the write path), redirect (report at the render path), or both; an
#: out-of-epic row proposes (the owner's fix is specified, not shipped).
BYPASS_BEHAVIOR_REFUSE = 'refuse'
BYPASS_BEHAVIOR_REDIRECT = 'redirect'
BYPASS_BEHAVIOR_REFUSE_AND_REDIRECT = 'refuse+redirect'
BYPASS_BEHAVIOR_PROPOSE = 'propose'
BYPASS_BEHAVIORS = (
    BYPASS_BEHAVIOR_REFUSE,
    BYPASS_BEHAVIOR_REDIRECT,
    BYPASS_BEHAVIOR_REFUSE_AND_REDIRECT,
    BYPASS_BEHAVIOR_PROPOSE,
)

#: Every recorded Muse plan-lifecycle bypass mapped to its named enforcement
#: point. Each row carries ``bypass_id``, the recorded ``occurrence`` (with
#: its decision-log anchor, so the row is traceable rather than asserted),
#: ``scope``, the enforcing ``gates`` (function names resolvable in this
#: module for in-epic rows, empty for out-of-epic ones), the ``seam``,
#: ``behavior``, the owning ``owner``, and a ``test_predicate`` stating what
#: test at what seam would fail before the fix and pass after. An in-epic row
#: with no resolvable gate, or an out-of-epic row with no owner plus concrete
#: predicate, is a prose-only row — the shape the epic's mechanism-only bar
#: refuses — and the registry's shape tests reject it as such.
BYPASS_ENFORCEMENT_POINTS = (
    {
        'bypass_id': 'lifecycle-skip-01',
        'occurrence': (
            'First self-reported plan-lifecycle skip by a Muse Spark 1.3 agent; '
            'recorded as the prior occurrence behind tooling-truthfulness decision '
            'abe498 (2026-09-11T20:50:30Z), which counts the PLAN-04 report as the '
            '2nd occurrence. Cost-benefit shortcut shape, self-reported on challenge.'
        ),
        'scope': BYPASS_SCOPE_OUT_OF_EPIC,
        'gates': (),
        'seam': 'plan-lifecycle core: phase_handshake verify --strict',
        'behavior': BYPASS_BEHAVIOR_PROPOSE,
        'owner': 'plan-marshall:plan-marshall',
        'test_predicate': (
            'phase_handshake verify --phase 5-execute --strict run against a plan '
            'directory advanced without its 4-plan artifacts must refuse; '
            'red = the handshake admits, green = it refuses.'
        ),
    },
    {
        'bypass_id': 'lifecycle-skip-02',
        'occurrence': (
            'PLAN-04 agent self-reported skipping the plan lifecycle '
            '(tooling-truthfulness decision abe498, 2026-09-11T20:50:30Z); the '
            'prevention analysis folded into the process-compliance Watch as items '
            '1-3, fail-closed gates owned by lifecycle machinery (decision 9678cd). '
            'Cost-benefit shortcut shape, self-reported on challenge.'
        ),
        'scope': BYPASS_SCOPE_OUT_OF_EPIC,
        'gates': (),
        'seam': 'plan-lifecycle core: manage-status transition guard (loop-exit-guard + pre-commit-verify-freshness)',
        'behavior': BYPASS_BEHAVIOR_PROPOSE,
        'owner': 'plan-marshall:plan-marshall',
        'test_predicate': (
            'manage-status transition --completed 5-execute run with pending tasks '
            'or an unverified tree must refuse with the pending/freshness cause '
            'named; red = the transition proceeds, green = it refuses.'
        ),
    },
    {
        'bypass_id': 'epic-slug-fill-03',
        'occurrence': (
            'model-provisioning decompose filled every plan-row slug with the epic '
            'slug; all writes succeeded and every structural check agreed (inbox '
            'model-provisioning-001.md; tooling-truthfulness decision d40c56, '
            '2026-09-13T17:24:53Z, third-occurrence finding absorbed as Open Defect); '
            'caught only by human reading.'
        ),
        'scope': BYPASS_SCOPE_IN_EPIC,
        'gates': ('_append_plan_row', '_shared_slug_rows', '_epic_slug_rows'),
        'seam': 'plan-orchestrator queue --add-row + resume-summary',
        'behavior': BYPASS_BEHAVIOR_REFUSE_AND_REDIRECT,
        'owner': 'plan-marshall:plan-orchestrator',
        'test_predicate': (
            'test_bypass_instrumentation.py::TestEpicSlugGate: a row whose slug '
            'equals the epic slug is refused at queue-write with NOTHING written '
            'and reported at resume-summary; the matched control with plan-short '
            'slugs admits and stays silent; red = admits/silent, green = '
            'refuses/reports.'
        ),
    },
)


def _epic_slug_rows(status_doc: dict[str, Any], epic_slug: str) -> tuple[list[dict[str, Any]], int, str]:
    """Report queued rows whose slug equals the epic slug.

    The case the N-sharing :func:`_shared_slug_rows` check misses: a single
    epic-slug row in an otherwise distinct queue shares nothing yet is exactly
    the model-provisioning mis-fill shape (every row filled with the epic slug
    starts as one such row). Scans every queued row with no shape filter using
    the same exact-equality slug comparison the queue-write lint uses — no
    second divergent comparison lives here. Each finding names the row identity
    plus the shared value.

    Returns ``(findings, slugs_scanned, state)`` so a zero states which zero
    it is. An unscannable queue (a present-but-non-list ``plans`` value)
    resolves to ``indeterminate``, never to a checked negative, per ADR-019.
    REPORTS only — the caller never rewrites the block.
    """
    plans = status_doc.get('plans', [])
    if not isinstance(plans, list):
        return [], 0, 'indeterminate'
    findings: list[dict[str, Any]] = []
    scanned = 0
    for row in plans:
        if not isinstance(row, dict):
            continue
        scanned += 1
        slug_value = row.get('slug', '')
        if not isinstance(slug_value, str):
            return [], 0, 'indeterminate'
        if slug_value == epic_slug:
            findings.append({'id': str(row.get('id', '')), 'slug': slug_value})
    return findings, scanned, 'measured'


# --- the advisory epic.md size flag -----------------------------------------
#
# ``cleanup`` Phase B relocates settled narrative out of ``epic.md``, and this flag
# is what names that remedy to a reader: an epic whose narrative has grown past the
# configured threshold is reported above it, so the next pass has a prompt. It is
# ADVISORY — it never blocks a verb — and it is raised by the READ verbs, because
# the operator meets it while reading the queue rather than in a report nobody
# opens.

#: The `orchestrator` block knob naming the `epic.md` byte size above which the
#: flag fires. Read through the configuration's own `orchestrator get` verb rather
#: than re-declaring the seeded default here, so the figure has ONE home.
EPIC_MD_WARN_BYTES_FIELD = 'epic_md_warn_bytes'

#: The flag's three values. `cleanup` NAMES the remedy and that is the point of the
#: field: a bare boolean would leave its reader to work out what to run.
EPIC_MD_COMPACTION_FLAG_CLEANUP = 'cleanup'
EPIC_MD_COMPACTION_FLAG_NONE = 'none'
EPIC_MD_COMPACTION_FLAG_UNKNOWN = 'unknown'


def _epic_md_bytes(root: Path) -> int | None:
    """The byte length of the epic's ``epic.md``, or ``None`` when it cannot be read."""
    try:
        return (root / FILE_EPIC).stat().st_size
    except OSError:
        return None


def _epic_md_warn_bytes(project_dir: Path | None = None) -> int | None:
    """The configured compaction threshold, or ``None`` when it cannot be read.

    ``project_config=True``: the knob is project CONFIGURATION, so it is read from
    the checkout's ``marshal.json`` even when a store override redirects the
    ledger. ``project_dir`` names the checkout to read; with none, the calling
    process's own checkout is read. A failed read, or a value that is not a
    positive integer, resolves to ``None`` — an unreadable setting is never a
    licence to guess a threshold.
    """
    payload = _script_payload(
        _CONFIG_NOTATION,
        ['orchestrator', 'get', '--field', EPIC_MD_WARN_BYTES_FIELD],
        project_config=True,
        cwd=project_dir,
    )
    if payload is None or payload.get('status') != 'success':
        return None
    value = payload.get('value')
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None
    return value


def _epic_md_size_flag(epic_bytes: int | None, warn_bytes: int | None, phase: str) -> dict[str, Any]:
    """Grade the epic's ``epic.md`` size into the advisory compaction flag.

    A CLOSED epic is never flagged: ``cleanup`` refuses a frozen tree, so naming it
    as the remedy would name an act the verb itself declines to perform. Its
    threshold is therefore not read at all, and ``epic_md_warn_bytes`` reports
    ``unknown`` — the answered absence of a measurement nobody took. With a live
    epic, an unreadable size or an unreadable threshold is ``unknown`` — a failed
    read is reported as one, never as a clean "below the knob".
    """
    measured: dict[str, Any] = {
        'epic_md_bytes': epic_bytes if epic_bytes is not None else 'unknown',
        'epic_md_warn_bytes': warn_bytes if warn_bytes is not None else 'unknown',
    }
    if phase == CLOSED_PHASE:
        return {**measured, 'epic_md_compaction_flag': EPIC_MD_COMPACTION_FLAG_NONE, 'epic_md_compaction_reason': ''}
    if epic_bytes is None:
        return {
            **measured,
            'epic_md_compaction_flag': EPIC_MD_COMPACTION_FLAG_UNKNOWN,
            'epic_md_compaction_reason': f'{FILE_EPIC} could not be read, so no size was compared',
        }
    if warn_bytes is None:
        return {
            **measured,
            'epic_md_compaction_flag': EPIC_MD_COMPACTION_FLAG_UNKNOWN,
            'epic_md_compaction_reason': (
                f'orchestrator.{EPIC_MD_WARN_BYTES_FIELD} could not be read, so no size was compared'
            ),
        }
    if epic_bytes > warn_bytes:
        return {
            **measured,
            'epic_md_compaction_flag': EPIC_MD_COMPACTION_FLAG_CLEANUP,
            'epic_md_compaction_reason': (
                f'{FILE_EPIC} is {epic_bytes} bytes, above the {warn_bytes}-byte '
                f'orchestrator.{EPIC_MD_WARN_BYTES_FIELD} knob — run `cleanup` to relocate settled narrative '
                f'to {FILE_HISTORY}'
            ),
        }
    return {**measured, 'epic_md_compaction_flag': EPIC_MD_COMPACTION_FLAG_NONE, 'epic_md_compaction_reason': ''}


def cmd_resume_summary(args: argparse.Namespace) -> dict[str, Any]:
    """Render START HERE and the Ordered Queue from the ledger. A READ: writes nothing.

    The returned ``summary`` field is the START-HERE block and ``ordered_queue``
    is the Ordered Queue table — both rendered by the SAME renderers
    :func:`render_queue_view` composes the committed ``queue-view.md`` from, and
    both derived purely from the assembled ledger view (the machine authority)
    and the staged specs. Nothing is pasted anywhere: the committed view is
    written only by ``regenerate-view`` (and ``compact``), so this verb stays a
    query (command-query separation) and a reconciling workflow calls
    ``regenerate-view`` when it means to persist.

    ``view_current`` says whether the committed ``queue-view.md`` is
    byte-identical to a fresh render of the current ledger. An absent
    ``queue-view.md`` reports ``false``: there is nothing current to point at.

    The inbox counts are the one part NOT read out of the ledger: they are
    derived at render time from the epic's ``inbox/`` directory via
    :func:`inbox_counts`, they are AUTHORITATIVE over any count sentence in
    ``resume_anchor``, and they appear in ``summary`` only — the committed view
    renders from the ledger alone. ``inbox_queued`` / ``inbox_archived`` /
    ``inbox_state`` ride the payload as top-level fields so a caller can
    reconcile them against ``inbox list`` without parsing the markdown block.

    Four detectors run on the RENDERED START-HERE block and ride the same payload
    beside ``summary``: ``count_divergences[]`` (a count the block claims that
    does not match its derivation from the ledger), ``contradictions[]`` (two
    mutually-exclusive claims inside one rendering), ``shared_slugs[]`` (N
    queued rows sharing one slug, with row identities plus the shared value;
    across machines this is also where a duplicate slug staged on two machines
    surfaces), and ``epic_slug_matches[]`` (any queued row whose slug equals the
    epic slug — the single-row mis-fill the N-sharing check misses). All four
    REPORT and none mutates. Each list rides with the population it was computed
    over, so a zero states which zero it is. An unscannable queue resolves each
    slug arm to ``indeterminate``, never to a checked negative.

    A ledger in the monolithic layout is refused with ``legacy_layout``; a row
    file that could not be read is named in ``unreadable_rows`` rather than
    silently absent from the rendering.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    ledger = _read_ledger(args.slug, allow_archived=True)
    refusal = _ledger_refusal(args.slug, ledger)
    if refusal is not None:
        return refusal
    status_doc = ledger.document
    root = _epic_root(args.slug, allow_archived=True)
    counts = inbox_counts(root / INBOX_SUBDIR)
    surfaces = _resolve_row_surfaces(status_doc, root)
    started = _started_not_transitioned(_ordered_plans(status_doc))
    archived = _archived_counts(root)
    plan_profile = _plan_profile_state(status_doc)
    summary = _build_summary(status_doc, counts, started=started, archived=archived, plan_profile=plan_profile)
    ordered_queue = _build_ordered_queue(status_doc, surfaces)
    view_current = _committed_view_matches(
        root, render_queue_view(status_doc, surfaces, slug=args.slug, archived=archived)
    )
    unreadable = _unreadable_row_names(ledger)
    divergences, count_claims_scanned = _count_divergences(summary, status_doc)
    contradictions, ratio_claims_scanned = _rendering_contradictions(summary)
    shared_slugs, slugs_scanned, slug_scan_state = _shared_slug_rows(status_doc)
    epic_slug_matches, epic_slug_scanned, epic_slug_scan_state = _epic_slug_rows(status_doc, args.slug)
    phase = str(status_doc.get('phase', '')).strip()
    # A closed epic's threshold is never read: `cleanup` refuses a frozen tree, so
    # the configuration subprocess would buy a figure nothing uses — and a hung
    # executor would stall a READ verb on an epic whose phase already settles it.
    warn_bytes = None if phase == CLOSED_PHASE else _epic_md_warn_bytes()
    size_flag = _epic_md_size_flag(
        _epic_md_bytes(root),
        warn_bytes,
        phase,
    )
    return {
        'status': 'success',
        'operation': 'resume-summary',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'inbox_queued': counts.queued,
        'inbox_archived': counts.archived,
        'inbox_state': 'present' if counts.present else 'missing',
        'count_claims_scanned': count_claims_scanned,
        'count_divergences_count': len(divergences),
        'count_divergences': divergences,
        'ratio_claims_scanned': ratio_claims_scanned,
        'contradictions_count': len(contradictions),
        'contradictions': contradictions,
        'slugs_scanned': slugs_scanned,
        'slug_scan_state': slug_scan_state,
        'shared_slugs_count': len(shared_slugs),
        'shared_slugs': shared_slugs,
        'epic_slug_scanned': epic_slug_scanned,
        'epic_slug_scan_state': epic_slug_scan_state,
        'epic_slug_matches_count': len(epic_slug_matches),
        'epic_slug_matches': epic_slug_matches,
        'started_not_transitioned_count': len(started),
        'started_not_transitioned': started,
        'unreadable_row_count': len(unreadable),
        'unreadable_rows': unreadable,
        'view_current': view_current,
        'plan_profile': plan_profile['effective_profile'],
        'plan_profile_named': plan_profile['name'],
        'plan_profile_pointer_state': plan_profile['pointer_state'],
        'plan_profile_source': plan_profile['source'],
        'plan_profile_document_state': plan_profile['document_state'],
        'plan_profile_document_path': plan_profile['document_path'],
        'plan_profile_falls_back_to_default': plan_profile['falls_back_to_default'],
        **size_flag,
        'summary': summary,
        'ordered_queue': ordered_queue,
    }


#: Wall-clock bound on the ``git mv`` relocation below. A tree rename is a
#: handful of syscalls, so this is a hang guard rather than a budget — and it is
#: stated because an unbounded ``subprocess.run`` would let a wedged git hold the
#: archive verb open indefinitely.
_GIT_MV_TIMEOUT_SECONDS = 120


def _relocate_epic_tree(source: Path, dest: Path) -> None:
    """Move an epic tree, preferring ``git mv`` so the move lands as a rename.

    The orchestrator corpus is git-tracked, so a plain filesystem move leaves
    the index holding a whole-tree deletion beside a whole-tree addition — the
    same bytes, with the relocation no longer readable as one. ``git mv`` stages
    the rename instead.

    The filesystem fallback is NOT optional, because three ordinary conditions
    leave ``git mv`` unable to run at all: no git executable on PATH; a
    ``source`` outside any repository, which is every ``PLAN_BASE_DIR`` fixture
    since those resolve into a tmp directory; and an untracked tree, which an
    epic created before the corpus became tracked state is. git moves nothing in
    each of those, so the fallback carries the whole relocation rather than
    completing a half-done one.

    The TIMEOUT arm is the exception, and it is why the fallback probes instead
    of moving unconditionally: a ``git mv`` killed at
    :data:`_GIT_MV_TIMEOUT_SECONDS` may already have renamed the tree on disk
    and only failed to write the index, so the source can be gone and the
    destination already in place. Moving blindly there would raise
    ``FileNotFoundError`` over a tree that is exactly where it belongs.
    """
    try:
        completed = subprocess.run(  # argv list, never a shell string; 'git' resolves via PATH by design
            ['git', '-C', str(source.parent), 'mv', str(source), str(dest)],
            check=False,
            capture_output=True,
            text=True,
            timeout=_GIT_MV_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        # git could not be launched, or was killed before it finished. The
        # launch failures performed no rename at all; a TimeoutExpired is
        # different — the on-disk rename may already have landed — so the
        # fallback below establishes the state rather than assuming it.
        pass
    else:
        if completed.returncode == 0:
            return
    if dest.exists() and not source.exists():
        # ALREADY relocated: the tree is at the destination and nothing remains
        # at the source, which is the post-condition this function exists to
        # reach. Returning cleanly here is the completed move, not a swallowed
        # failure — the caller already refused a pre-existing ``dest``, so this
        # state can only have been produced by the relocation just attempted.
        return
    shutil.move(str(source), str(dest))


def cmd_archive(args: argparse.Namespace) -> dict[str, Any]:
    """Relocate a *closed* epic tree to ``archived-orchestrators/{slug}/``.

    A mechanical, post-close directory move (the fourth deterministic
    operation this script owns) — never a judgement call. Order of checks:

    - source absent, dest present → idempotent success (``already_archived``).
    - source absent, dest absent → ``error: not_found``.
    - source present, epic phase is not ``closed`` → ``error: not_closed`` with
      an actionable message; NO move is performed.
    - source present AND dest present → ``error: archive_conflict`` (never
      clobber the frozen audit record).
    - otherwise → create the archived parent and relocate the tree via
      :func:`_relocate_epic_tree` (``git mv`` where it can run, a filesystem
      move otherwise), returning ``archived_to``.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    source = _epic_root(args.slug)
    dest = get_archived_orchestrator_dir(args.slug)
    if not source.exists():
        if dest.exists():
            return {
                'status': 'success',
                'operation': 'archive',
                'slug': args.slug,
                'store': ORCHESTRATOR_STORE,
                'already_archived': True,
                'archived_to': str(dest),
            }
        return _error(
            args.slug,
            'not_found',
            f'epic {args.slug!r} has no active or archived tree to archive',
        )
    # The phase is a HEADER field, so it is read through the header probe alone:
    # archive is a format-agnostic directory move, and it relocates a closed epic
    # whichever ledger layout its tree is in (the queue/, the anchor and the
    # generated view travel with the tree).
    phase = read_header(source)[1].get('phase', '')
    if phase != 'closed':
        return _error(
            args.slug,
            'not_closed',
            f'epic {args.slug} is phase={phase}; run close first, then archive',
            phase=phase,
        )
    if dest.exists():
        return _error(
            args.slug,
            'archive_conflict',
            f'epic {args.slug!r} already has an archived tree at {dest}; refusing to clobber the audit record',
            archived_to=str(dest),
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    _relocate_epic_tree(source, dest)
    return {
        'status': 'success',
        'operation': 'archive',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'already_archived': False,
        'archived_to': str(dest),
    }


def _spec_paths(root: Path) -> list[Path]:
    """Enumerate the epic's staged spec files, sorted for determinism."""
    plans_dir = root / PLANS_SUBDIR
    if not plans_dir.is_dir():
        return []
    return sorted(path for path in plans_dir.glob(SPEC_GLOB) if path.is_file())


def _archived_specs(root: Path) -> tuple[list[Path], str]:
    """List ``plans/archive/`` ONCE, returning ``(paths, state)``.

    ``state`` is ``present`` / ``missing`` / ``unlistable``. The paths and the
    state come from the SAME listing call, so a cross-check cannot pair an empty
    path list with ``present`` — the shape that made a failed listing look like a
    checked-and-empty archive.
    """
    directory = root / PLANS_SUBDIR / PLANS_ARCHIVE_SUBDIR
    try:
        entries = sorted(directory.iterdir())
    except FileNotFoundError:
        return [], 'missing'
    except OSError:
        return [], 'unlistable'
    return [path for path in entries if path.match(SPEC_GLOB) and path.is_file()], 'present'


def _archived_spec_paths(root: Path) -> list[Path]:
    """Enumerate the epic's archived spec files, sorted for determinism.

    The spec-side twin of ``_orchestrator_ledger.read_archived_rows``: the live
    corpus is read FLAT, so an archived spec is invisible to every live-side
    reader by construction. The one reader that needs it is the duplicate-work
    read, which must compare a new spec against what the epic already shipped.
    A listing failure is reported by :func:`_archived_specs`, whose state this
    discards; callers that publish a count or a population use that state too.
    """
    return _archived_specs(root)[0]


def _archived_row_total(root: Path) -> int | None:
    """Count the archived queue rows, or ``None`` when ``queue/archive/`` cannot be listed.

    The row-side twin of :func:`_archived_spec_count`, so the two halves of the
    archive population answer *the same kind of zero*: absent is a measured
    ``0``, unlistable is ``None``.
    """
    read = read_archived_rows(root)
    return None if read.state == QUEUE_UNLISTABLE else len(read.rows)


def _archived_spec_count(root: Path) -> int | None:
    """Count the archived spec files, or ``None`` when the directory cannot be listed.

    An absent archive is a measured ``0``; an archive that exists but cannot be
    listed is ``None``. ``Path.is_dir``/``Path.glob`` swallow the permission
    error that separates the two, so the listing is done with the call that
    raises and the two zeros are held apart — the same rule the layout module
    applies to ``queue/`` and ``queue/archive/``.
    """
    paths, state = _archived_specs(root)
    if state == 'unlistable':
        return None
    return len(paths)


def _resolve_spec(paths: list[Path], plan_id: str) -> tuple[Path | None, str]:
    """Resolve ``plan_id``'s spec among ``paths``, with the corpus's ambiguity rule.

    ``_resolve_corpus_spec``'s rule, reused rather than re-invented: an EXACT stem
    wins, a single prefix match resolves, and more than one prefix match is
    AMBIGUOUS rather than first-sorted. The archive moves two files as one unit,
    so picking the wrong spec would strand the intended one — the ambiguity has to
    be refused, never guessed.
    """
    exact = [path for path in paths if path.stem == plan_id]
    if len(exact) == 1:
        return exact[0], 'found'
    if len(exact) > 1:
        return None, 'ambiguous'
    prefixed = [path for path in paths if path.stem.startswith(f'{plan_id}-')]
    if len(prefixed) == 1:
        return prefixed[0], 'found'
    if len(prefixed) > 1:
        return None, 'ambiguous'
    return None, 'absent'


def _spec_for_row(root: Path, plan_id: str) -> tuple[Path | None, str]:
    """The live spec of ``plan_id`` as ``(path, state)``; state is found/absent/ambiguous."""
    return _resolve_spec(_spec_paths(root), plan_id)


def _archived_spec_for_row(root: Path, plan_id: str) -> tuple[Path | None, str]:
    """The archived spec of ``plan_id`` as ``(path, state)``."""
    return _resolve_spec(_archived_spec_paths(root), plan_id)


def _charter_path(root: Path, workstream: str) -> Path | None:
    """The charter file of ``workstream``, or ``None`` when the epic carries none."""
    directory = root / WORKSTREAMS_SUBDIR
    if not directory.is_dir() or not workstream:
        return None
    for path in sorted(directory.glob(WORKSTREAM_GLOB)):
        if path.is_file() and (path.stem == workstream or path.stem.startswith(f'{workstream}-')):
            return path
    return None


def _archived_charter_path(root: Path, workstream: str) -> Path | None:
    """The archived charter file of ``workstream``, or ``None`` when none is archived."""
    directory = root / WORKSTREAMS_SUBDIR / WORKSTREAMS_ARCHIVE_SUBDIR
    if not directory.is_dir() or not workstream:
        return None
    for path in sorted(directory.glob(WORKSTREAM_GLOB)):
        if path.is_file() and (path.stem == workstream or path.stem.startswith(f'{workstream}-')):
            return path
    return None


def _pending_landing_senders(slug: str) -> tuple[set[str], str]:
    """The senders whose queued inbox messages an archive would strand.

    A landing message is drained by ``analyze`` through the queue row's own
    stamps (``--transition shipped`` and three ``--set-row`` calls), and a
    mutation of an archived row is refused. Moving the row while such a message
    is still queued would therefore make the message undrainable. The same holds
    for a sender's ``stream-end`` lifecycle marker, which is the per-sender
    closure record the drain must still note.

    Returns ``(senders, reason)``; a non-empty ``reason`` means the inbox could
    not be looked at, which is NOT an empty pending set — the caller fails
    closed rather than reading an unreadable inbox as "nothing pending".
    """
    listed = cmd_inbox_list(argparse.Namespace(slug=slug))
    if listed.get('status') != 'success':
        return set(), str(listed.get('message', 'inbox could not be read'))
    if listed.get('inbox_state') != 'present':
        return set(), ''
    senders: set[str] = set()
    for row in listed.get('messages', []):
        if not isinstance(row, dict) or not row.get('valid'):
            continue
        lifecycle = str(row.get('lifecycle', '')).strip().lower()
        if lifecycle == 'stream-end' or str(row.get('kind', '')) == 'landing':
            senders.add(str(row.get('sender_id', '')))
    return senders, ''


def _move_ledger_file(source: Path, dest: Path) -> str:
    """Move one ledger file NO-OVERWRITE; return the outcome token.

    ``git mv`` runs first so a tracked move reaches the index as a rename, and it
    refuses an occupied destination itself. The filesystem fallback is not
    ``shutil.move``: that replaces an existing destination on Unix, so a
    destination created between the precheck and the move would be silently
    clobbered. The fallback publishes with ``os.link`` (which fails on an
    occupied name) and then unlinks the source; across devices, where a link
    cannot be made, it creates the destination with ``O_CREAT|O_EXCL``. The
    no-overwrite contract is therefore enforced by the publishing call, not by
    the caller's check.

    Returns ``archive_conflict`` when the destination is occupied, and the empty
    string when the move landed. An ``OSError`` the caller must handle is raised:
    a partially published destination is removed first.
    """
    if dest.exists():
        return ARCHIVE_SKIP_ARCHIVE_CONFLICT
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        completed = subprocess.run(  # argv list; 'git' resolves via PATH by design
            ['git', '-C', str(source.parent), 'mv', str(source), str(dest)],
            check=False,
            capture_output=True,
            text=True,
            timeout=_GIT_MV_TIMEOUT_SECONDS,
        )
        if completed.returncode == 0:
            return ''
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        os.link(str(source), str(dest))
    except FileExistsError:
        return ARCHIVE_SKIP_ARCHIVE_CONFLICT
    except OSError:
        try:
            handle = os.open(str(dest), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            return ARCHIVE_SKIP_ARCHIVE_CONFLICT
        try:
            with os.fdopen(handle, 'wb') as target, open(str(source), 'rb') as origin:
                shutil.copyfileobj(origin, target)
        except OSError:
            try:
                os.unlink(str(dest))
            except OSError:
                pass
            raise
        try:
            os.unlink(str(source))
        except OSError:
            # Both paths exist now. Remove the destination THIS attempt published
            # so the state is the pre-move one, then report the failure — a move
            # that leaves two copies is worse than one that did not happen.
            try:
                os.unlink(str(dest))
            except OSError:
                pass
            raise
        return ''
    try:
        os.unlink(str(source))
    except OSError:
        try:
            os.unlink(str(dest))
        except OSError:
            pass
        raise
    return ''


def _charter_after_move(root: Path, workstream: str, live_rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The charter move a just-emptied workstream owes, or ``None``.

    A charter moves in the SAME call that empties its workstream, and only then:
    the move that just landed put a row of this workstream under
    ``queue/archive/``, so the archived side is satisfied by construction, and
    what remains to check is that no LIVE row is left and the charter has not
    already moved. A workstream that never had a row holds neither side and is
    left where it is.
    """
    if any(str(row.get('workstream', '')) == workstream for row in live_rows):
        return None
    charter = _charter_path(root, workstream)
    if charter is None or _archived_charter_path(root, workstream) is not None:
        return None
    dest = root / WORKSTREAMS_SUBDIR / WORKSTREAMS_ARCHIVE_SUBDIR / charter.name
    if dest.exists():
        return {
            'kind': 'charter',
            'plan': '',
            'workstream': workstream,
            'outcome': ARCHIVE_SKIP_ARCHIVE_CONFLICT,
            'source': str(charter),
            'destination': str(dest),
        }
    # A DECISION only: the caller performs the move, so a preview can report the
    # same decision without writing.
    return {
        'kind': 'charter',
        'plan': '',
        'workstream': workstream,
        'outcome': 'moved',
        'source': str(charter),
        'destination': str(dest),
    }


def _archive_one_plan(
    root: Path,
    row: dict[str, Any],
    live_rows: list[dict[str, Any]],
    pending_senders: set[str],
    inbox_reason: str,
    *,
    dry_run: bool,
    charter_allowed: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Decide and (unless previewing) perform ONE plan's pair move.

    Returns ``(moved, skip)``. ``skip`` is set when the plan must not be stranded
    or must not move at all, and ``moved`` is then empty. A preview runs the SAME
    decision and reports the same source/destination pairs with an
    ``would_move`` outcome, so a ``--dry-run`` cannot describe a different
    population from the apply it previews.

    The spec moves before the row, so an interrupted move leaves a spec whose
    row still reflects it rather than a row with no spec beside it; and a row
    that turns out to be unmovable puts the already-moved spec back, so the pair
    is never left half-moved.
    """
    plan_id = str(row.get('id', ''))
    status = str(row.get('status', ''))
    if status not in TERMINAL_PLAN_STATUSES:
        # The status guard runs on EVERY form, the per-plan one included. A
        # sweep pre-filters to terminal rows, but naming one plan directly must
        # not be a way around that: a ``staged``, ``launched``, ``running`` or
        # ``parked`` row is live work, and an unknown status is not terminal
        # either (an unreadable status is unobserved, never finished).
        return [], {
            'plan': plan_id,
            'reason': ARCHIVE_SKIP_LIVE_ROW,
            'detail': f'the row is {status or "status-less"}, which is not a terminal status',
        }
    if status in SHIPPED_PLAN_STATUSES and not (row.get('pr') and row.get('landing')):
        return [], {
            'plan': plan_id,
            'reason': ARCHIVE_SKIP_SHIPPED_UNSTAMPED,
            'detail': 'a shipped row owes its `pr` and `landing` stamps before it may be archived',
        }
    if inbox_reason:
        return [], {'plan': plan_id, 'reason': ARCHIVE_SKIP_INBOX_UNREADABLE, 'detail': inbox_reason}
    if _row_identities(row) & pending_senders:
        return [], {
            'plan': plan_id,
            'reason': ARCHIVE_SKIP_LANDING_MESSAGE_PENDING,
            'detail': 'a landing or lifecycle message from this plan is still queued in the inbox',
        }
    spec, spec_state = _spec_for_row(root, plan_id)
    if spec_state == 'ambiguous':
        return [], {
            'plan': plan_id,
            'reason': ARCHIVE_SKIP_AMBIGUOUS_SPEC,
            'detail': f'more than one staged spec matches {plan_id}; the pair cannot be moved unambiguously',
        }
    archived_paths, archived_listing = _archived_specs(root)
    if archived_listing == 'unlistable':
        # An archive that cannot be listed may already hold this plan's spec, so a
        # move could create a duplicate pair. The move is refused rather than
        # guessed; a MISSING archive is a measured empty one and moves normally.
        return [], {
            'plan': plan_id,
            'reason': ARCHIVE_SKIP_ARCHIVE_UNLISTABLE,
            'detail': 'the archive directory could not be listed; the pair cannot be proven absent from it',
        }
    archived_spec, archived_state = _resolve_spec(archived_paths, plan_id)
    if spec is None or archived_spec is not None or archived_state == 'ambiguous':
        return [], {
            'plan': plan_id,
            'reason': ARCHIVE_SKIP_HALF_ARCHIVED,
            'detail': 'the pair is never split: the row is live but its spec is absent or already archived',
        }
    row_source = row_path(root, plan_id)
    spec_dest = root / PLANS_SUBDIR / PLANS_ARCHIVE_SUBDIR / spec.name
    row_dest = archive_dir(root) / row_source.name
    for dest in (spec_dest, row_dest):
        if dest.exists():
            return [], {
                'plan': plan_id,
                'reason': ARCHIVE_SKIP_ARCHIVE_CONFLICT,
                'detail': f'{dest} already exists; nothing is overwritten',
            }
    outcome = 'would_move' if dry_run else 'moved'
    if not dry_run:
        try:
            conflict = _move_ledger_file(spec, spec_dest)
        except OSError as exc:
            return [], {
                'plan': plan_id,
                'reason': ARCHIVE_SKIP_MOVE_FAILED,
                'detail': f'the spec move raised {exc.__class__.__name__}: {exc}; nothing was moved',
            }
        if conflict:
            return [], {'plan': plan_id, 'reason': conflict, 'detail': f'{spec_dest} already exists'}
    moved: list[dict[str, Any]] = [
        {'kind': 'spec', 'plan': plan_id, 'outcome': outcome, 'source': str(spec), 'destination': str(spec_dest)},
    ]
    if not dry_run:
        try:
            conflict = _move_ledger_file(row_source, row_dest)
        except OSError as exc:
            # Put the spec back so the pair is never half-moved, and say whether
            # the rollback itself landed: a rollback that failed is a state the
            # operator must repair, not a silent partial move.
            restored, _ = _resolve_spec(_spec_paths(root), plan_id)
            if restored is not None:
                rollback_note = 'the spec was already back in place'
            else:
                try:
                    rollback_conflict = _move_ledger_file(spec_dest, spec)
                except OSError as rollback_exc:
                    rollback_note = (
                        f'the spec rollback ALSO failed ({rollback_exc.__class__.__name__}: '
                        f'{rollback_exc}); {spec_dest.name} remains archived and must be moved back by hand'
                    )
                else:
                    rollback_note = (
                        'the spec was returned'
                        if not rollback_conflict
                        else (
                            f'the spec rollback was refused ({rollback_conflict}); {spec_dest.name} remains '
                            'archived and must be moved back by hand'
                        )
                    )
            # The spec move COMPLETED before the row failed. Report it with the
            # failure when the rollback did not undo it, so the report and the view
            # regeneration count a move that happened.
            failed_rollback = 'remains archived' in rollback_note
            return (moved if failed_rollback else []), {
                'plan': plan_id,
                'reason': ARCHIVE_SKIP_MOVE_FAILED,
                'detail': f'the row move raised {exc.__class__.__name__}: {exc}; {rollback_note}',
            }
        if conflict:
            # Put the spec back so the pair is never half-moved. The rollback's
            # EXCEPTION and its CONFLICT return are both checked: `_move_ledger_file`
            # reports an occupied destination by RETURNING, not raising, and an
            # unchecked return would claim the spec was returned while it stays
            # archived.
            try:
                rollback_conflict = _move_ledger_file(spec_dest, spec)
            except OSError as rollback_exc:
                return moved, {
                    'plan': plan_id,
                    'reason': conflict,
                    'detail': (
                        f'{row_dest.name} already exists, and the spec rollback ALSO failed '
                        f'({rollback_exc.__class__.__name__}: {rollback_exc}); {spec_dest.name} remains '
                        'archived and must be moved back by hand'
                    ),
                }
            if rollback_conflict:
                return moved, {
                    'plan': plan_id,
                    'reason': conflict,
                    'detail': (
                        f'{row_dest.name} already exists, and the spec rollback was refused ({rollback_conflict}); '
                        f'{spec_dest.name} remains archived and {spec.name} is occupied — repair both by hand'
                    ),
                }
            return [], {'plan': plan_id, 'reason': conflict, 'detail': f'{row_dest} already exists'}
    moved.append(
        {'kind': 'row', 'plan': plan_id, 'outcome': outcome, 'source': str(row_source), 'destination': str(row_dest)}
    )
    remaining_live = [other for other in live_rows if str(other.get('id', '')) != plan_id]
    charter = _charter_after_move(root, str(row.get('workstream', '')), remaining_live) if charter_allowed else None
    if charter is not None:
        if charter['outcome'] == 'moved':
            if dry_run:
                charter = {**charter, 'outcome': 'would_move'}
            else:
                try:
                    if _move_ledger_file(Path(charter['source']), Path(charter['destination'])):
                        charter = {**charter, 'outcome': ARCHIVE_SKIP_ARCHIVE_CONFLICT}
                except OSError as exc:
                    # The pair has already moved; report the charter failure
                    # beside it rather than raising, so a sweep keeps the
                    # completed pair and continues with its remaining candidates.
                    charter = {
                        **charter,
                        'outcome': ARCHIVE_SKIP_MOVE_FAILED,
                        'detail': f'{exc.__class__.__name__}: {exc}',
                    }
        moved.append(charter)
    return moved, None


def _restore_one_plan(root: Path, plan_id: str) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Move one archived pair back to the live queue and corpus, repairing a half-move.

    Three states are recoverable, and the half states are the point: an
    interrupted forward move leaves a live row with an archived spec (or the
    reverse), and the archive verb refuses that pair as ``half_archived``
    forever. ``--restore`` is the sanctioned repair for BOTH halves — it moves
    whichever side is missing back into place — so it resolves a half state rather
    than leaving it for the operator, and the one repair it cannot complete (a
    raising move, a refused rollback) is REPORTED as the half state it leaves,
    never raised with nothing said. A pair already live is an idempotent success
    reported as ``already_live``.
    """
    live_row = row_path(root, plan_id)
    archived_row = archived_row_path(root, plan_id)
    live_spec, live_state = _spec_for_row(root, plan_id)
    archived_spec, archived_state = _archived_spec_for_row(root, plan_id)
    if live_row.exists() and live_spec is not None:
        return [], {
            'plan': plan_id,
            'reason': 'already_live',
            'detail': 'the pair is already in the live queue and corpus',
        }
    if (live_state == 'ambiguous' or archived_state == 'ambiguous') and live_spec is None:
        return [], {
            'plan': plan_id,
            'reason': ARCHIVE_SKIP_AMBIGUOUS_SPEC,
            'detail': f'more than one spec matches {plan_id}; the pair cannot be resolved unambiguously',
        }
    if archived_row.exists() and not live_row.exists():
        # A row that cannot be read would be published into the live queue and
        # then fail on the first reader, so the source row is validated BEFORE
        # either half moves — through the ledger module's own reader.
        parsed, reason = read_row_file(archived_row)
        if not isinstance(parsed, dict):
            return [], {
                'plan': plan_id,
                'reason': 'row_unreadable',
                'detail': f'{archived_row.name} cannot be read ({reason}); nothing was moved',
            }
    moved: list[dict[str, Any]] = []
    if live_row.exists() and live_spec is None:
        # Half state: the row is live but its spec is archived. Put the spec
        # back; the row is already where it belongs.
        if archived_spec is None:
            return [], {
                'plan': plan_id,
                'reason': ARCHIVE_SKIP_HALF_ARCHIVED,
                'detail': 'the row is live but no spec exists in either corpus',
            }
        spec_dest = root / PLANS_SUBDIR / archived_spec.name
        if spec_dest.exists():
            return [], {
                'plan': plan_id,
                'reason': ARCHIVE_SKIP_ARCHIVE_CONFLICT,
                'detail': f'{spec_dest} already exists; nothing is overwritten',
            }
        conflict = _move_ledger_file(archived_spec, spec_dest)
        if conflict:
            return [], {'plan': plan_id, 'reason': conflict, 'detail': f'{spec_dest} already exists'}
        moved.append(
            {
                'kind': 'spec',
                'plan': plan_id,
                'outcome': 'repaired',
                'source': str(archived_spec),
                'destination': str(spec_dest),
            }
        )
    elif archived_row.exists() and live_spec is not None and archived_spec is None:
        # Half state: the spec is live but its row is archived.
        row_dest = root / 'queue' / archived_row.name
        if row_dest.exists():
            return [], {
                'plan': plan_id,
                'reason': ARCHIVE_SKIP_ARCHIVE_CONFLICT,
                'detail': f'{row_dest} already exists; nothing is overwritten',
            }
        conflict = _move_ledger_file(archived_row, row_dest)
        if conflict:
            return [], {'plan': plan_id, 'reason': conflict, 'detail': f'{row_dest} already exists'}
        moved.append(
            {
                'kind': 'row',
                'plan': plan_id,
                'outcome': 'repaired',
                'source': str(archived_row),
                'destination': str(row_dest),
            }
        )
    elif archived_row.exists() and archived_spec is not None:
        spec_dest = root / PLANS_SUBDIR / archived_spec.name
        row_dest = root / 'queue' / archived_row.name
        for _source, dest in ((archived_spec, spec_dest), (archived_row, row_dest)):
            if dest.exists():
                return [], {
                    'plan': plan_id,
                    'reason': ARCHIVE_SKIP_ARCHIVE_CONFLICT,
                    'detail': f'{dest} already exists; nothing is overwritten',
                }
        conflict = _move_ledger_file(archived_spec, spec_dest)
        if conflict:
            return [], {'plan': plan_id, 'reason': conflict, 'detail': f'{spec_dest} already exists'}
        moved.append(
            {
                'kind': 'spec',
                'plan': plan_id,
                'outcome': 'restored',
                'source': str(archived_spec),
                'destination': str(spec_dest),
            }
        )
        try:
            conflict = _move_ledger_file(archived_row, row_dest)
        except OSError as exc:
            # The spec IS restored; report it WITH the failure instead of
            # discarding the completed move, so the caller can count it and
            # regenerate the view for the half state that now exists.
            return moved, {
                'plan': plan_id,
                'reason': ARCHIVE_SKIP_MOVE_FAILED,
                'detail': (
                    f'the row move raised {exc.__class__.__name__}: {exc}; the spec was restored and the row '
                    'remains archived — re-run --restore to finish'
                ),
            }
        if conflict:
            try:
                rollback = _move_ledger_file(spec_dest, archived_spec)
            except OSError as exc:
                # The row move was refused and the spec is now LIVE: a raising
                # rollback would propagate as an uncaught crash over a half state
                # the caller still has to report, so the completed move is KEPT in
                # the report and the failure is named beside it.
                return moved, {
                    'plan': plan_id,
                    'reason': ARCHIVE_SKIP_MOVE_FAILED,
                    'detail': (
                        f'{row_dest} already exists and the spec rollback raised '
                        f'{exc.__class__.__name__}: {exc}; the spec is live — repair by hand'
                    ),
                }
            # The REFUSED rollback leaves the same half state the raising one does —
            # the spec is live — so it is reported the same way: with the completed
            # move kept, never as an empty report that undercounts `files_moved`. A
            # rollback that SUCCEEDED put the spec back, so nothing remains moved and
            # the empty set is the report.
            return (moved if rollback else []), {
                'plan': plan_id,
                'reason': conflict,
                'detail': (
                    f'{row_dest} already exists'
                    + (
                        '; the spec rollback was refused, so the spec is live — repair by hand'
                        if rollback
                        else '; the spec was returned'
                    )
                ),
            }
        moved.append(
            {
                'kind': 'row',
                'plan': plan_id,
                'outcome': 'restored',
                'source': str(archived_row),
                'destination': str(row_dest),
            }
        )
    else:
        found = 'archived spec only' if archived_spec is not None else 'neither row nor spec'
        return [], {
            'plan': plan_id,
            'reason': ARCHIVE_SKIP_HALF_ARCHIVED,
            'detail': f'nothing to restore: found {found}',
        }
    restored_row = live_row if live_row.exists() else (root / 'queue' / archived_row.name)
    row, _reason = read_row_file(restored_row)
    workstream = str(row.get('workstream', '')) if isinstance(row, dict) else ''
    archived_charter = _archived_charter_path(root, workstream)
    if archived_charter is not None:
        charter_dest = root / WORKSTREAMS_SUBDIR / archived_charter.name
        if not charter_dest.exists():
            try:
                charter_conflict = _move_ledger_file(archived_charter, charter_dest)
            except OSError as exc:
                moved.append(
                    {
                        'kind': 'charter',
                        'plan': '',
                        'workstream': workstream,
                        'outcome': ARCHIVE_SKIP_MOVE_FAILED,
                        'source': str(archived_charter),
                        'destination': str(charter_dest),
                        'detail': f'{exc.__class__.__name__}: {exc}',
                    }
                )
                return moved, {
                    'plan': plan_id,
                    'reason': ARCHIVE_SKIP_MOVE_FAILED,
                    'detail': (
                        f'the charter move raised {exc.__class__.__name__}: {exc}; the completed moves were kept '
                        'and the charter remains archived — re-run --restore to finish'
                    ),
                }
            if not charter_conflict:
                moved.append(
                    {
                        'kind': 'charter',
                        'plan': '',
                        'workstream': workstream,
                        'outcome': 'restored',
                        'source': str(archived_charter),
                        'destination': str(charter_dest),
                    }
                )
    return moved, None


def cmd_archive_plan(args: argparse.Namespace) -> dict[str, Any]:
    """Archive a terminal plan's row and spec as one unit, sweep, or restore a pair.

    The deterministic archive step ``analyze`` ends a landing's reconciliation
    with, and the catch-up sweep that reaches terminal rows no landing reached.

    Three forms:

    - ``--plan-id PLAN-NN`` — the per-landing form. It applies at once (the call
      is narrow and the landing reconciliation is its own review); ``--dry-run``
      previews and moves nothing.
    - ``--sweep`` — every terminal row still in ``queue/``. A dry run unless
      ``--apply`` is given.
    - ``--restore --plan-id PLAN-NN`` — moves a pair back, for a landing that
      must be re-opened.

    All forms move one unit per plan: ``queue/{id}.json`` and the matching
    ``plans/{spec}`` into ``queue/archive/`` and ``plans/archive/``. A pair is
    never split. When the move leaves a workstream with no live row and at least
    one archived row, its charter moves into ``workstreams/archive/`` in the same
    call. A ``staged``, ``launched``, ``running`` or ``parked`` row — the LIVE
    set — is never touched, and an unknown status is not terminal either: it
    stays live and is named.

    A plan the verb must not strand is refused BY NAME while the others of a
    sweep still move: a row whose status is not terminal (``live_row`` — the
    per-plan form runs the same guard the sweep's pre-filter applies), a
    ``shipped``/``landed`` row missing ``pr`` or ``landing``
    (``shipped_unstamped``), a row whose sender still has a landing or
    lifecycle message queued in the epic inbox (``landing_message_pending``),
    and a row whose spec is absent or already archived while the row is live
    (``half_archived``). An existing archive file is never overwritten
    (``archive_conflict``), a second run is a no-op (``already_archived``), and
    an unreadable inbox is refused (``inbox_unreadable``) rather than read as
    "nothing pending".
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    restore = bool(getattr(args, 'restore', False))
    sweep = bool(getattr(args, 'sweep', False))
    plan_id = getattr(args, 'plan_id', None)
    apply_sweep = bool(getattr(args, 'apply', False))
    dry_run = bool(getattr(args, 'dry_run', False))
    if restore and (sweep or apply_sweep or dry_run):
        return _error(
            args.slug,
            'wrong_parameters',
            '--restore takes --plan-id alone: it neither sweeps nor previews',
        )
    if restore and plan_id is None:
        return _error(args.slug, 'wrong_parameters', '--restore requires --plan-id')
    if sweep and plan_id is not None:
        return _error(
            args.slug,
            'wrong_parameters',
            '--sweep covers every terminal row and takes no --plan-id',
        )
    if apply_sweep and not sweep:
        return _error(args.slug, 'wrong_parameters', '--apply belongs to --sweep')
    if dry_run and (sweep or restore):
        return _error(
            args.slug,
            'wrong_parameters',
            '--dry-run previews the per-plan form; a sweep is already a dry run unless --apply is given',
        )
    if not restore and not sweep and plan_id is None:
        return _error(
            args.slug,
            'wrong_parameters',
            'name one form: --plan-id PLAN-NN (per landing), --sweep, or --restore --plan-id PLAN-NN',
        )
    if plan_id is not None and not _ADD_ROW_PLAN_ID_RE.match(plan_id):
        return _error(
            args.slug,
            'invalid_plan_id',
            f'--plan-id must be a plan id ({PLAN_ID_SEGMENT}), got: {plan_id}',
        )
    root = _epic_root(args.slug)
    if not root.is_dir():
        return _error(args.slug, 'not_found', f'epic {args.slug!r} has no active store tree')
    phase = str(read_header(root)[1].get('phase', '') or '')
    if phase == CLOSED_PHASE:
        # A closed epic is the frozen audit record, and it can still sit at the
        # active path until `archive` relocates it. Path resolution alone does not
        # exclude it, so the phase is checked the way `compact` checks it.
        return _error(
            args.slug,
            'refused_closed',
            f'epic {args.slug} is phase=closed; its tree is the frozen audit record and no plan pair is moved in it',
            phase=phase,
        )
    ledger = assemble_view(root)
    refusal = _ledger_refusal(args.slug, ledger)
    if refusal is not None:
        return refusal
    live_rows = [row for row in ledger.document.get('plans', []) if isinstance(row, dict)]
    mode = 'restore' if restore else ('sweep' if sweep else 'plan')
    # The archive totals are read BEFORE any move, so `files_moved` and the
    # archived totals are populations of the same instant rather than of two.
    archived_rows_before = _archived_row_total(root)
    archived_specs_before = _archived_spec_count(root)
    moved: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    stayed_live: list[dict[str, Any]] = []
    already: list[dict[str, Any]] = []
    preview_workstreams: set[str] = set()
    if restore:
        with held_guard(root / QUEUE_GUARD_FILE):
            try:
                restored_entries, skip = _restore_one_plan(root, str(plan_id))
                moved.extend(restored_entries)
            except OSError as exc:
                # A restore moves two files (and possibly a charter); a failure
                # between them must be REPORTED as the half state it may leave,
                # never propagated as an uncaught crash with no report.
                skip = {
                    'plan': plan_id,
                    'reason': ARCHIVE_SKIP_MOVE_FAILED,
                    'detail': (
                        f'the restore raised {exc.__class__.__name__}: {exc}; the pair may be half-restored — '
                        'inspect plans/, plans/archive/ and queue/archive/ and re-run --restore to repair'
                    ),
                }
        if skip is not None and skip['reason'] == 'already_live':
            # An idempotent restore is a success, not a refusal: it is reported
            # in `already_archived[]` (the pair is already in the live state) and
            # NOT in `skipped[]`, whose rows all mean "this plan did not get what
            # the call asked for".
            already.append({'plan': plan_id, 'reason': 'already_live'})
            if not dry_run:
                _retry_charter(root, row_path(root, str(plan_id)), live_rows, moved, direction='restore')
        elif skip is not None:
            skipped.append(skip)
    else:
        pending_senders, inbox_reason = _pending_landing_senders(args.slug)
        if sweep:
            candidates = [row for row in live_rows if str(row.get('status', '')) in TERMINAL_PLAN_STATUSES]
            for row in live_rows:
                if str(row.get('status', '')) not in TERMINAL_PLAN_STATUSES:
                    stayed_live.append({'plan': str(row.get('id', '')), 'status': str(row.get('status', ''))})
            if not apply_sweep:
                dry_run = True
        else:
            candidates = [row for row in live_rows if str(row.get('id', '')) == plan_id]
            if not candidates:
                archived = archived_row_path(root, str(plan_id))
                if archived.exists():
                    already.append({'plan': plan_id, 'reason': 'already_archived'})
                    if not dry_run:
                        _retry_charter(root, archived, live_rows, moved, direction='archive')
                else:
                    return _error(args.slug, 'plan_not_found', f'plan {plan_id!r} not found in the live queue')
        for row in candidates:
            plan_key = str(row.get('id', ''))
            # The status decision and the moves run inside the queue guard, and
            # the row is RE-READ under it: a row transitioned by another session
            # between the assembled view and this point would otherwise be moved
            # on a stale status.
            with held_guard(root / QUEUE_GUARD_FILE):
                fresh, fresh_reason = read_row_file(row_path(root, plan_key))
                if not isinstance(fresh, dict):
                    skipped.append(
                        {
                            'plan': plan_key,
                            'reason': 'row_unreadable',
                            'detail': f'the row file could not be re-read under the queue guard ({fresh_reason}); '
                            'nothing was moved',
                        }
                    )
                    continue
                # Workstream MEMBERSHIP is re-read under the same guard: a session
                # that staged a row of this workstream after the assembled view
                # would otherwise be invisible, and the charter would move while
                # that row is still waiting to run.
                membership = read_rows(root)
                charter_allowed = not membership.unreadable_rows
                fresh_live = [row for row in membership.rows if isinstance(row, dict)]
                preview_moved, skip = _archive_one_plan(
                    root,
                    fresh,
                    fresh_live,
                    pending_senders,
                    inbox_reason,
                    dry_run=dry_run,
                    charter_allowed=charter_allowed and not dry_run,
                )
            if preview_moved:
                # A completed spec move is reported even when the row was refused, so
                # `files_moved` and the view regeneration count it.
                moved.extend(preview_moved)
            if skip is not None:
                skipped.append(skip)
                continue
            workstream = str(fresh.get('workstream', ''))
            if workstream:
                preview_workstreams.add(workstream)
            live_rows = [other for other in live_rows if str(other.get('id', '')) != plan_key]
        # A preview computes the charter move AFTER every candidate, against the
        # live set the apply would leave. Computing it per plan inside the loop read
        # the SAME workstream's other sweep candidates as still live, so a dry run
        # under-reported a charter move the apply makes on the workstream's last
        # archived plan. The unreadable-row guard applies to this deferred decision
        # exactly as the apply applies it: an unreadable row may belong to the
        # workstream, so no charter move is previewed when membership is unproven.
        if dry_run and not read_rows(root).unreadable_rows:
            for workstream in sorted(preview_workstreams):
                charter = _charter_after_move(root, workstream, live_rows)
                if charter is not None and charter.get('outcome') == 'moved':
                    moved.append({**charter, 'outcome': 'would_move'})
    touched_plans = {entry['plan'] for entry in moved if entry.get('plan')}
    completed_plans = {
        entry['plan']
        for entry in moved
        if entry.get('plan') and entry.get('outcome') in ('moved', 'restored', 'repaired')
    }
    proposed_plans = {entry['plan'] for entry in moved if entry.get('plan') and entry.get('outcome') == 'would_move'}
    population = {
        'live_rows_total': len(ledger.document.get('plans', [])),
        'plans_moved': len(completed_plans),
        'plans_proposed': len(proposed_plans),
        'files_moved': sum(1 for entry in moved if entry.get('outcome') in ('moved', 'restored', 'repaired')),
        'files_proposed': sum(1 for entry in moved if entry.get('outcome') == 'would_move'),
        'plans_skipped': len(skipped),
        'stayed_live': len(stayed_live),
        'plans_reported': len(touched_plans) + len(skipped) + len(stayed_live),
        'archived_rows_before': archived_rows_before,
        'archived_specs_before': archived_specs_before,
        'archived_rows_after': _archived_row_total(root),
        'archived_specs_after': _archived_spec_count(root),
    }
    directories = _archive_directory_report(moved, skipped, stayed_live)
    # The move changes the archived populations and removes the terminal row from
    # START HERE, so the generated view is stale the moment the pair lands. The
    # verb regenerates it through the SAME writer `regenerate-view` uses, rather
    # than leaving a workflow to remember a second call.
    view_written = False
    view_refusal: dict[str, Any] | None = None
    completed = any(entry.get('outcome') in ('moved', 'restored', 'repaired') for entry in moved)
    # A retry also regenerates: a previous call may have moved the pair and then
    # been unable to write the view (an unreadable row elsewhere), and once that
    # row is repaired a repeat call must finish the job rather than report
    # `already_archived` over a stale view. The writer is a no-op (`written:
    # false`) when the view is current.
    if not dry_run and (completed or already):
        view = _write_queue_view(args.slug, root)
        view_refusal = view.refusal
        view_written = view.written
    return {
        'status': 'success',
        'operation': 'archive-plan',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'mode': mode,
        'dry_run': dry_run,
        'view_written': view_written,
        'view_refusal': view_refusal,
        'moved': moved,
        'skipped': skipped,
        'stayed_live': stayed_live,
        'already_archived': already,
        'directories': directories,
        'population': population,
    }


def _retry_charter(
    root: Path,
    row_source: Path,
    live_rows: list[dict[str, Any]],
    moved: list[dict[str, Any]],
    *,
    direction: str,
) -> None:
    """Finish a charter move a previous, interrupted call left behind.

    A call that moved the pair and stopped before the charter leaves the next call
    reporting ``already_archived`` (or ``already_live`` on restore). That branch
    used to do nothing, so the charter never moved. It is re-checked here against
    the row's workstream, in the DIRECTION the call is moving: an archive moves
    the charter into ``workstreams/archive/``, a restore brings it back. Asking a
    restore to apply the archive rule would always find the restored row blocking
    it and never repair anything.
    """
    row, _reason = read_row_file(row_source)
    workstream = str(row.get('workstream', '')) if isinstance(row, dict) else ''
    if not workstream:
        return
    if direction != 'restore':
        # The SAME unreadable-row guard the per-call path applies: a row nobody
        # could read may belong to this workstream, so membership cannot be
        # proven and the charter is not moved. A repeat call after the row is
        # repaired re-runs this retry and finishes the job.
        if read_rows(root).unreadable_rows:
            return
    if direction == 'restore':
        archived_charter = _archived_charter_path(root, workstream)
        if archived_charter is None:
            return
        dest = root / WORKSTREAMS_SUBDIR / archived_charter.name
        if dest.exists():
            return
        try:
            conflict = _move_ledger_file(archived_charter, dest)
        except OSError as exc:
            # The pair is already live; the charter is the only thing left, so the
            # failure is REPORTED as its own row rather than dropped — the operator
            # sees an unfinished charter beside an `already_live` pair.
            moved.append(
                {
                    'kind': 'charter',
                    'plan': '',
                    'workstream': workstream,
                    'outcome': ARCHIVE_SKIP_MOVE_FAILED,
                    'source': str(archived_charter),
                    'destination': str(dest),
                    'detail': f'{exc.__class__.__name__}: {exc}',
                }
            )
            return
        if not conflict:
            moved.append(
                {
                    'kind': 'charter',
                    'plan': '',
                    'workstream': workstream,
                    'outcome': 'restored',
                    'source': str(archived_charter),
                    'destination': str(dest),
                }
            )
        return
    # The ARCHIVE decision and move run under the queue guard, with membership
    # re-read inside it: the caller's `live_rows` is a pre-guard snapshot, and a
    # session that stages a readable row of this workstream between the snapshot and
    # the move would otherwise lose its charter.
    with held_guard(root / QUEUE_GUARD_FILE):
        membership = read_rows(root)
        if membership.unreadable_rows:
            return
        fresh_live = [row for row in membership.rows if isinstance(row, dict)]
        charter = _charter_after_move(root, workstream, fresh_live)
        if charter is None:
            return
        if charter['outcome'] == 'moved':
            try:
                if _move_ledger_file(Path(charter['source']), Path(charter['destination'])):
                    charter = {**charter, 'outcome': ARCHIVE_SKIP_ARCHIVE_CONFLICT}
            except OSError as exc:
                charter = {**charter, 'outcome': ARCHIVE_SKIP_MOVE_FAILED, 'detail': f'{exc.__class__.__name__}: {exc}'}
        moved.append(charter)


def _archive_directory_report(
    moved: list[dict[str, Any]], skipped: list[dict[str, Any]], stayed_live: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """One report row per directory, each reconciling to its OWN population.

    Every row counts the entries that directory actually holds — a moved file of
    that kind, the plans whose pair was refused (they stayed), the plans that
    were never candidates — so ``moved + skipped + stayed_live`` is that
    directory's population and nothing else. A refusal is a PLAN-level fact, so
    it is counted in each of the row and spec rows; the charter row has no
    per-plan refusals, and its ``skipped`` counts the charter moves an existing
    destination refused. A refused charter is recorded in ``moved[]`` with
    ``outcome: archive_conflict`` — the verb records the attempt where the pair
    landed — and is counted here under ``skipped``, never as moved.
    """
    directories = (
        (f'{PLANS_SUBDIR}/{PLANS_ARCHIVE_SUBDIR}', 'spec'),
        ('queue/archive', 'row'),
        (f'{WORKSTREAMS_SUBDIR}/{WORKSTREAMS_ARCHIVE_SUBDIR}', 'charter'),
    )
    rows: list[dict[str, Any]] = []
    for directory, kind in directories:
        moved_here = sum(
            1
            for entry in moved
            if entry['kind'] == kind
            and entry.get('outcome') not in (ARCHIVE_SKIP_ARCHIVE_CONFLICT, ARCHIVE_SKIP_MOVE_FAILED)
        )
        if kind == 'charter':
            skipped_here = sum(
                1
                for entry in moved
                if entry['kind'] == 'charter'
                and entry.get('outcome') in (ARCHIVE_SKIP_ARCHIVE_CONFLICT, ARCHIVE_SKIP_MOVE_FAILED)
            )
            stayed_here = 0
        else:
            skipped_here = len(skipped)
            stayed_here = len(stayed_live)
        rows.append(
            {
                'directory': directory,
                'moved': moved_here,
                'skipped': skipped_here,
                'stayed_live': stayed_here,
                'population': moved_here + skipped_here + stayed_here,
            }
        )
    return rows


def _spec_matches_row(path: Path, plan_id: str) -> bool:
    """True when ``path`` is the spec file of the queue row ``plan_id``.

    The layout contract names specs ``plans/PLAN-NN-{plan_slug}.md`` while the
    row id is the bare ``PLAN-NN`` prefix, so the match is exact-or-prefix on the
    stem WITH the separating hyphen. The hyphen is load-bearing: without it
    ``PLAN-1`` would claim ``PLAN-10-foo.md``.
    """
    return path.stem == plan_id or path.stem.startswith(f'{plan_id}-')


def _read_spec(path: Path) -> tuple[str | None, str]:
    """Read one spec file, returning ``(text, error_code)``.

    A file that cannot be read is REPORTED, never silently dropped — the same
    report-never-skip rule ``inbox list`` applies. ``error_code`` is the empty
    string on success.
    """
    try:
        return path.read_text(encoding='utf-8'), ''
    except (OSError, UnicodeDecodeError):
        return None, 'unreadable'


#: Wall-clock budget for a single read-only git call. A hung git degrades the
#: readiness report to ``indeterminate`` rather than stalling the verb outright.
_GIT_READ_TIMEOUT_SECONDS = 30

#: The CLOSED set of read-only git operations this script may run, each mapped to
#: the exact argv it expands to. This table is the single authority: a caller
#: names an OPERATION and never supplies git arguments, so the argv reaching
#: :func:`subprocess.run` is always a constant selected from here rather than
#: anything a caller composed. That is what keeps ``cleanup restart-check`` a
#: pure readiness PROBE — an unrestricted argv seam would let a later caller
#: route a mutating command through a verb whose entire contract is that it
#: observes without writing, and no amount of care at the call sites would make
#: that unreachable. Adding a read is a one-line addition here; adding a WRITE
#: is a visible change to a table that says it holds only reads.
#:
#: The table holds every ARGUMENT-FREE read. Three reads in this module take a
#: caller-supplied REVISION and therefore cannot be a constant argv at all —
#: :func:`_resolve_footprint_base`, :func:`_git_tree_diff` and
#: :func:`_resolve_anchor_sha`. Each validates its revision against a closed regex
#: before it reaches argv, so the caller still contributes no git ARGUMENT, only a
#: ref or sha of a shape that was checked; all three remain read-only. They are
#: named here so this table is read as the argument-free registry it is rather
#: than as a claim that no other git call exists.
_GIT_READ_OPERATIONS: dict[str, tuple[str, ...]] = {
    'head-sha': ('rev-parse', 'HEAD'),
    'worktree-status': ('status', '--porcelain'),
}


def _git_read(operation: str, *, directory: Path | None = None) -> tuple[str | None, str]:
    """Run one read-only git operation BY NAME, returning ``(stdout, error)``.

    The single ARGUMENT-FREE git seam in this script. ``operation`` selects an
    entry of :data:`_GIT_READ_OPERATIONS`; the argv is never caller-composed.
    ``directory`` is the checkout the read targets — ``git -C {directory}`` — so
    a caller that must observe a DIFFERENT checkout than the process's cwd can
    say so without composing an argument. ``None`` keeps the historical
    behaviour of reading the cwd's checkout.
    ``(None, reason)`` is returned whenever the command could not be observed —
    git unreachable, a timeout, or a non-zero exit — and the reason names which.
    Callers translate that into an *unobservable* outcome, never into a failing
    one.

    An operation absent from the table raises :class:`KeyError` rather than
    degrading to unobservable. That is deliberate: an unknown operation is a
    defect in THIS module, and reporting it as "git is not readable" would dress
    a coding error up as an environmental one — the confident-signal-hides-a-
    caveat shape this verb exists to remove. The table is closed and its only
    callers are in this file, so no input can reach that branch.

    The timeout is what keeps "unobservable" reachable at all. Without it a hung
    git — a stale index lock, or a very large worktree — blocks forever, and
    because :func:`_worktree_signal` calls this seam twice, ``cleanup
    restart-check`` would stall with no verdict rather than degrading to
    ``indeterminate``. A hang is therefore mapped onto the existing unobservable
    path instead of being allowed to consume the caller.
    """
    argv = _GIT_READ_OPERATIONS[operation]
    prefix = ['git', '-C', str(directory)] if directory is not None else ['git']
    try:
        completed = subprocess.run(
            [*prefix, *argv], capture_output=True, text=True, check=False, timeout=_GIT_READ_TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired:
        return None, f'git {" ".join(argv)} timed out after {_GIT_READ_TIMEOUT_SECONDS}s'
    except OSError as exc:
        return None, f'git could not be run ({exc.__class__.__name__})'
    if completed.returncode != 0:
        return None, f'git {" ".join(argv)} exited {completed.returncode}'
    return completed.stdout.strip(), ''


def _current_head_sha() -> str:
    """Return the current HEAD sha, or the empty string when it cannot be read.

    The tip half of the staleness comparison, and the value echoed in the
    ``head_sha`` payload field. An unresolvable HEAD is NOT read as "nothing
    moved": the empty string matches no ``checked_at`` prefix and resolves no tree
    diff, so any row that reaches the diff branch — a parsed verdict on a
    ``declarative`` surface whose comparison ``head_unchanged`` did not already
    settle — falls through to :data:`STALENESS_DIFF_UNAVAILABLE` and reports
    ``stale: true`` with that basis named. A row that never reaches the diff
    branch is unaffected: an unparsed verdict keeps
    :data:`STALENESS_VERDICT_UNPARSED` with ``stale: false``, and a
    non-``declarative`` surface resolves :data:`STALENESS_SURFACE_NOT_DECLARATIVE`
    first. The "not stale" versus "staleness was not computable" distinction a
    caller needs is therefore carried explicitly by ``staleness_basis`` rather
    than inferred from an empty echo.
    """
    output, _ = _git_read('head-sha')
    return output or ''


def _git_tree_diff(base: str, head: str) -> list[str] | None:
    """Repo-relative paths differing between two TREES, or ``None`` when unanswerable.

    ``git diff --name-only {base} {head}`` is a two-tree comparison, not a walk of
    the commits between them, so the answer is identical whether the two shas are
    related by a fast-forward, a rebase or a force-push, and a change plus its
    revert cancels out instead of counting as a difference. This is the technique
    ``phase-6-finalize``'s ``verdict_currency.resolve_changed_paths`` established;
    it is mirrored rather than imported, because this skill cannot import across
    bundle boundaries.

    Both revisions are caller-supplied text — ``base`` comes off a verdict bullet
    authored in a spec file — so each is validated against a closed hex shape
    before it reaches argv: ``base`` against :data:`_CHECKED_AT_RE` (the same
    7-40 hex prefix the grammar admits) and ``head`` against
    :data:`_CURRENCY_SHA_RE` (a full sha). Nothing option-like, and no shell
    metacharacter, can ride into the command.

    ``None`` is returned on EVERY unanswerable path — a revision of the wrong
    shape, a sha git can no longer resolve, a timeout, a git that could not run —
    and the caller MUST treat it as *not compared*, never as an empty difference.
    """
    if not _CHECKED_AT_RE.match(base) or not _CURRENCY_SHA_RE.match(head):
        return None
    try:
        completed = subprocess.run(
            ['git', 'diff', '--name-only', base, head, '--'],
            capture_output=True,
            text=True,
            check=False,
            timeout=_GIT_READ_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def _resolve_anchor_sha(anchor: str) -> str | None:
    """Resolve one verdict anchor to a FULL commit sha, or ``None`` when it resolves to none.

    The caller-side half of the staleness derivation's purity split, and the
    reason :func:`classify_staleness` and :func:`_head_unchanged` can stay pure.
    The grammar admits a 7-39 character ABBREVIATION (:data:`_CHECKED_AT_RE`), so
    an anchor abbreviating some OTHER commit that happens to share a prefix with
    HEAD satisfied :func:`_head_unchanged`'s prefix test — and because that branch
    is decided FIRST, git never got the chance to report the abbreviation as
    ambiguous or unknown. The error direction was ``stale: false``, a fail-OPEN
    reading inside a classifier that fails CLOSED on every other uncertainty.
    Resolving the anchor HERE removes the abbreviation before the classifier ever
    sees it, without putting git inside a function whose contract is that it has
    none.

    ``None`` is returned on EVERY unresolved path — an anchor of the wrong shape,
    an abbreviation git reports as ambiguous, a sha git can no longer resolve, a
    timeout, a git that could not run, or output that is not a single commit sha.
    The caller treats every one of them as an unresolved anchor and lets the row
    report :data:`STALENESS_DIFF_UNAVAILABLE`, the basis that already means
    *nothing was compared* — so no seventh member joins :data:`STALENESS_BASES`
    and the vocabulary stays a closed six.

    The argv mirrors :func:`_resolve_footprint_base`: ``rev-parse --verify
    --end-of-options`` with a ``^{commit}`` suffix, so the anchor contributes only
    a hex token of a shape already checked — nothing option-like or range-like can
    ride into the command — and the answer is exactly one commit object rather
    than a tag object or a multi-line list.
    """
    if not _CHECKED_AT_RE.match(anchor):
        return None
    try:
        completed = subprocess.run(
            ['git', 'rev-parse', '--verify', '--end-of-options', f'{anchor}^{{commit}}'],
            capture_output=True,
            text=True,
            check=False,
            timeout=_GIT_READ_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    sha = completed.stdout.strip()
    return sha if _CURRENCY_SHA_RE.match(sha) else None


def _fenced_mask(lines: list[str]) -> list[bool]:
    """Return a per-line mask marking every line that belongs to a fenced block.

    Delimiter lines are masked along with the body, so a caller can test one
    index without also testing its neighbours. BOTH decisions — whether a line
    OPENS a block and whether it CLOSES one — are taken against the CommonMark
    clauses enumerated at :data:`_FENCE_DELIMITER_RE`, so the mask agrees with
    what the spec author sees rendered. A block opens only on a delimiter
    indented at most three spaces whose info string is admissible for its fence
    character, and closes only on a delimiter indented at most three spaces,
    built from the SAME character as the opener, AT LEAST AS LONG as the opener,
    and carrying no info string. The opening run's LENGTH is therefore retained,
    not just its character — a four-backtick block that contains a
    three-backtick example stays open across that example instead of ending at
    it. An unterminated fence runs to the end of the document.

    The property held here is FIDELITY to the rendered document, not a uniform
    bias toward one reading. The two are not the same, and an earlier revision
    of this docstring claimed the latter: that every branch treats text which
    may be code as code, never the reverse. That claim was false in the opening
    direction and is withdrawn — declining to CLOSE on a four-space-indented
    delimiter widens the masked run, while declining to OPEN on one narrows it,
    and both are the CommonMark reading. Both error directions are real damage:
    an over-wide mask hides a genuine heading, and an over-narrow one admits a
    fenced look-alike as one.

    Every line-wise scan in this module consumes this mask. Without it a
    ``# comment`` inside a fenced example matches :data:`_HEADING_RE` and
    truncates the enclosing section, which silently narrows a population while
    the count that rides beside it still reports the full denominator.

    A fence inside a BLOCK QUOTE is a fence too: its delimiter is read through the
    quote prefix (:data:`_QUOTE_PREFIX_RE`), while a fence opened OUTSIDE a quote
    keeps reading the raw line — inside a plain fence a `> ~~~` line is literal
    code, not a delimiter. The container a fence was opened in is tracked, so a
    quoted fence also ENDS where its quote does: a non-blank line without the `>`
    marker closes it and is itself read normally, instead of masking the rest of the
    document.
    """
    mask = [False] * len(lines)
    open_char = ''
    open_length = 0
    open_quoted = False
    for index, line in enumerate(lines):
        # A fence inside a BLOCK QUOTE is a fence, and the two containers are kept
        # apart: a fence opened OUTSIDE a quote is never closed by a quoted line
        # (inside a plain fence `> ~~~` is literal code), and a fence opened inside
        # one ends when the quote does (a non-blank line without the `>` marker),
        # so a quoted example can never mask the rest of the document.
        quoted = _QUOTE_PREFIX_RE.match(line) is not None
        candidate = _QUOTE_PREFIX_RE.sub('', line) if quoted else line
        if open_char:
            if open_quoted and not quoted and line.strip():
                open_char, open_length, open_quoted = '', 0, False
            else:
                mask[index] = True
                closing = _FENCE_DELIMITER_RE.match(candidate if open_quoted else line)
                if (
                    closing is not None
                    and closing.group('fence')[0] == open_char
                    and len(closing.group('fence')) >= open_length
                    and not closing.group('info').strip()
                ):
                    open_char, open_length, open_quoted = '', 0, False
                continue
        match = _FENCE_DELIMITER_RE.match(candidate)
        if match is None:
            continue
        run = match.group('fence')
        info = match.group('info')
        if run[0] == _BACKTICK and _BACKTICK in info:
            # Not an opening fence: a backtick fence's info string may not carry
            # a backtick, so this is an ordinary paragraph line — the shape a
            # sentence takes when it opens with the fence marker and then quotes
            # inline code. Masking it would swallow the rest of the document.
            continue
        mask[index] = True
        open_char, open_length, open_quoted = run[0], len(run), quoted
    return mask


def _section_span(lines: list[str], heading_re: re.Pattern[str], fenced: list[bool] | None = None) -> tuple[int, int]:
    """Return the ``[start, end)`` line span of one section's body.

    ``(-1, -1)`` when the document carries no matching heading. The body ends at
    the next heading of any level, so a subsection never leaks into the parent.

    Both heading scans — the one that OPENS the section and the one that closes
    it — skip fenced lines, per :func:`_fenced_mask`. ``fenced`` is computed from
    ``lines`` when not supplied, so a caller that already holds the mask passes
    it rather than rebuilding it.
    """
    if fenced is None:
        fenced = _fenced_mask(lines)
    start = -1
    for index, line in enumerate(lines):
        if not fenced[index] and heading_re.match(line):
            start = index + 1
            break
    if start < 0:
        return (-1, -1)
    for index in range(start, len(lines)):
        if not fenced[index] and _HEADING_RE.match(lines[index]):
            return (start, index)
    return (start, len(lines))


def _spec_claim(path: Path, repo_root: Path) -> SpecClaim | None:
    """Classify one spec through the single reader, or ``None`` when it declares no surface.

    The spec-side entry point for the file-overlap collision class and for the
    Ordered Queue's Surface cell: a staged spec carries its surface in
    ``## Expected Surface``, where a launched plan carries it in
    ``references.json`` ``affected_files``.

    ``None`` means the spec carries NO ``## Expected Surface`` section — a
    distinct state from a section that resolves to no path, which comes back as
    a ``prose`` claim. Callers keep the two apart; collapsing them is the defect
    that made an undeclared surface read as a clean disjoint pass.

    A caller that has NOT already established the file is readable folds the
    reader's other :class:`UnclassifiableSpecError` cause into this same ``None``,
    which is why no caller may infer ``absent`` from ``None`` alone: ``absent``
    and ``unreadable`` are told apart by re-reading the file, as
    :func:`_surface_state` does.
    """
    try:
        return classify_spec(path, repo_root)
    except UnclassifiableSpecError:
        return None


def _claimed_paths(claim: SpecClaim | None) -> set[str]:
    """The resolved claimed entries of one classification, as a comparable set."""
    if claim is None:
        return set()
    return {entry.path for entry in claim.claimed}


def _claimed_intents(claim: SpecClaim | None) -> dict[str, str]:
    """Each claimed path's settled intent, keyed by path.

    A path claimed twice with different intents resolves to ``rewrite``, the more
    cautious of the two: the plan is doing more than appending to it. A path
    absent from the map is ``rewrite`` by the reader's own default.
    """
    if claim is None:
        return {}
    intents: dict[str, str] = {}
    for entry in claim.claimed:
        if intents.get(entry.path) == INTENT_REWRITE:
            continue
        intents[entry.path] = entry.intent
    return intents


def _surface_state(path: Path, repo_root: Path) -> tuple[str, SpecClaim | None]:
    """Classify one spec into the :data:`SURFACE_STATES` vocabulary.

    Returns the state and the classification behind it, or ``None`` for the two
    states in which the reader produced none. The two refusal causes are told
    apart HERE — by re-reading the file — rather than folded into one, because
    ``absent`` (a spec that declared no surface) and ``unreadable`` (a spec
    nothing could read) are different facts about the corpus and only the first
    is a spec-authoring gap.
    """
    try:
        claim = classify_spec(path, repo_root)
    except UnclassifiableSpecError:
        text, _ = _read_spec(path)
        return (SURFACE_ABSENT if text is not None else SURFACE_UNREADABLE, None)
    return (claim.spec_class, claim)


def cmd_corpus_surfaces(args: argparse.Namespace) -> dict[str, Any]:
    """Publish every spec's DECLARED surface, its derivation status, and the population.

    The read verb the disjointness gate decides on. It exists so that verdict is
    a PARSER decision with a stated population rather than a reader's judgement
    over a rendered table cell — symmetric with ``corpus verdicts``, which backs
    the prep-ready test the same way.

    Every count rides with the population it was computed over, and the class
    tally spans the WHOLE :data:`SURFACE_STATES` vocabulary so a class no spec is
    in publishes a stated zero (ADR-014). ``admits_disjointness_check`` is the
    field the gate keys on: it is true ONLY for a ``declarative`` surface, so an
    absent or unresolvable declaration is ``indeterminate`` and can never render
    as a clean pass (ADR-019, named in the payload as
    :data:`SURFACE_GOVERNING_AUTHORITY`).

    Read-only: no spec is written, and no verdict is stamped.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    root = _epic_root(args.slug, allow_archived=True)
    if not root.is_dir():
        return _error(args.slug, 'not_found', f'epic {args.slug!r} has no store tree')

    repo_root = Path(cwd_checkout_root())
    spec_paths = _spec_paths(root)
    rows: list[dict[str, Any]] = []
    claimed: list[dict[str, str]] = []
    excluded: list[dict[str, str]] = []
    unresolved: list[dict[str, str]] = []
    tally = dict.fromkeys(SURFACE_STATES, 0)

    for path in spec_paths:
        state, claim = _surface_state(path, repo_root)
        tally[state] += 1
        plan_id = claim.plan_id if claim is not None else path.name
        rows.append(
            {
                'plan_id': plan_id,
                'spec': path.name,
                'derivation_status': state,
                'admits_disjointness_check': state not in SURFACE_INDETERMINATE_STATES,
                'claimed_count': len(claim.claimed) if claim is not None else 0,
                'excluded_count': len(claim.excluded) if claim is not None else 0,
                'unresolved_count': len(claim.unresolved) if claim is not None else 0,
                'evidence': claim.evidence if claim is not None else f'no classification: {state}',
            }
        )
        if claim is None:
            continue
        claimed.extend({'plan_id': plan_id, 'path': e.path, 'kind': e.kind, 'intent': e.intent} for e in claim.claimed)
        excluded.extend(
            {'plan_id': plan_id, 'path': e.path, 'kind': e.kind, 'intent': e.intent} for e in claim.excluded
        )
        unresolved.extend({'plan_id': plan_id, 'raw': raw} for raw in claim.unresolved)

    indeterminate = sum(tally[state] for state in SURFACE_INDETERMINATE_STATES)
    return {
        'status': 'success',
        'operation': 'corpus-surfaces',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'governing_authority': SURFACE_GOVERNING_AUTHORITY,
        'specs_total': len(spec_paths),
        'specs_scanned': len(rows),
        'unreadable_count': tally[SURFACE_UNREADABLE],
        'indeterminate_count': indeterminate,
        'admitting_count': tally[SURFACE_DECLARATIVE],
        'class_tally': [{'derivation_status': s, 'count': tally[s]} for s in SURFACE_STATES],
        'specs': rows,
        'claimed_count': len(claimed),
        'claimed': claimed,
        'excluded_count': len(excluded),
        'excluded': excluded,
        'unresolved_count': len(unresolved),
        'unresolved': unresolved,
    }


# --- the Done-when authoring lint --------------------------------------------
#
# ``corpus lint-done-whens`` is the script half of the Done-when rules the
# plan-spec template and ``decompose.md`` Step 4 state. Both rules are string
# facts over one spec's own text, so neither is left to a reader's judgement: the
# check IS the rule, and the docs name the verb that applies it.

DONE_WHEN_RULE_FAILS_AT = 'fails_at_beside_preservation'
DONE_WHEN_RULE_HOLDS_AT = 'holds_at_over_hypothesis'
DONE_WHEN_RULES = (DONE_WHEN_RULE_FAILS_AT, DONE_WHEN_RULE_HOLDS_AT)

#: A Done-when unit opens with its label: the italic/bold ``*Done when:*`` form
#: the corpus writes, or a heading that names it. Only a LABEL opens a unit —
#: prose that merely mentions a Done-when is not one.
_DONE_WHEN_LABEL = re.compile(r'^done[\s-]+when\b', re.IGNORECASE)
_DONE_WHEN_HEADING = re.compile(r'^#{1,6}[ \t]+.*done[\s-]+when', re.IGNORECASE)

_FAILS_AT = re.compile(r'fails at', re.IGNORECASE)
_HOLDS_AT = re.compile(r'holds at', re.IGNORECASE)
#: The words that state behaviour ALREADY holds. A Done-when carrying one of them
#: beside ``fails at`` asks for a failing observation of something it also says is
#: unchanged. The look-arounds keep a HYPHENATED compound out: the word in
#: ``statement-keeps-default`` names a rule, it does not assert a state.
_PRESERVATION_WORD = re.compile(r'(?<![\w-])(?:still|keeps|unchanged)(?![\w-])', re.IGNORECASE)
#: A DOUBLE-quoted segment. A word inside one is NAMED, not asserted — a spec that
#: quotes this rule's own vocabulary (``beside the words "still"``) is describing
#: the defect, not committing it. Single quotes are deliberately NOT stripped: an
#: ordinary contraction's apostrophes would pair up and swallow the clause.
_QUOTED_SEGMENT = re.compile(r'"[^"]*"')
#: A commit id, or the template's own placeholder — never a code symbol.
_SHA_TOKEN = re.compile(r'^(?:[0-9a-f]{7,40}|\{sha\})$', re.IGNORECASE)
#: Clause boundaries inside one Done-when unit.
_CLAUSE_SPLIT = re.compile(r'(?<=[.;:])\s+')
_CODE_SPAN = re.compile(r'`([^`]+)`')


def _fenced_line_indices(lines: list[str]) -> set[int]:
    """The indices of the lines that sit inside a fenced block.

    Delegates to the module's OWN CommonMark fence mask — the reader the surface and
    claim scans already use — so a Done-when or HYPOTHESIS line inside an example is
    masked exactly as a fenced path is. A second scanner here would drift from it,
    and already had: it opened a fence on a backtick delimiter carrying a backtick in
    its info string, which the mask correctly reads as prose.
    """
    return {index for index, fenced in enumerate(_fenced_mask(lines)) if fenced}


def _done_when_units(text: str) -> list[str]:
    """Every Done-when unit in a spec body, whitespace-collapsed.

    A unit opens with the Done-when label at the start of a line and runs to the
    next blank line, or with a Done-when heading whose body runs to the next
    heading. Both shapes occur in the corpus, so both are read. A fenced block is
    a SAMPLE: no line inside one opens or extends a unit.
    """
    lines = text.splitlines()
    fenced = _fenced_line_indices(lines)
    units: list[str] = []
    index = 0
    while index < len(lines):
        if index in fenced:
            index += 1
            continue
        stripped = lines[index].strip()
        if _DONE_WHEN_HEADING.match(stripped):
            collected: list[str] = []
            index += 1
            while index < len(lines) and (index in fenced or not lines[index].lstrip().startswith('#')):
                if index not in fenced:
                    collected.append(lines[index])
                index += 1
            units.append(' '.join(' '.join(collected).split()))
            continue
        if _DONE_WHEN_LABEL.match(stripped.lstrip('*_- \t')):
            collected = [stripped]
            index += 1
            while index < len(lines) and lines[index].strip():
                if index not in fenced:
                    collected.append(lines[index].strip())
                index += 1
            units.append(' '.join(' '.join(collected).split()))
            continue
        index += 1
    return [unit for unit in units if unit]


def _hypothesis_symbols(text: str) -> dict[str, str]:
    """Every code symbol an UNSETTLED ``HYPOTHESIS`` claim names, with its line.

    A claim that already carries a ``corroborated`` verdict is SETTLED — the
    template keeps the ``HYPOTHESIS`` label after settlement and adds one nested
    ``verdict:`` bullet — so the label alone is not the test. The claims are read
    through the one claim-section parser, which pairs each claim with its verdict.
    """
    lines = text.splitlines()
    symbols: dict[str, str] = {}
    for claim in _parse_claim_section(lines)['claims']:
        if not str(claim['text']).startswith('HYPOTHESIS:'):
            continue
        raw_verdict = str(claim['verdict_text'])
        parsed = _parse_verdict_text(raw_verdict) if raw_verdict else None
        if parsed is not None and parsed.get('verdict') == 'corroborated':
            continue
        index = int(claim['line'])
        end = int(claim['block_end'])
        line = lines[index] if 0 <= index < len(lines) else ''
        block = ' '.join(part.strip() for part in lines[index:end])
        for span in _CODE_SPAN.findall(block):
            token = span.strip()
            if token and not _SHA_TOKEN.match(token):
                symbols.setdefault(token, line.strip())
    return symbols


def _done_when_findings(spec: str, text: str) -> list[dict[str, str]]:
    """The two Done-when contradictions one spec carries, clause by clause."""
    findings: list[dict[str, str]] = []
    symbols = _hypothesis_symbols(text)
    for unit in _done_when_units(text):
        # Rule 1 is judged over ONE CLAUSE — the destructive shape is "X fails at
        # `sha` … still/keeps/unchanged" asserting the SAME behaviour. A unit that
        # states a "fails at" arm and a separate "holds at … must keep holding" arm
        # is the CORRECT shape the rule asks for, and unit scope would flag it.
        for clause in (part.strip() for part in _CLAUSE_SPLIT.split(unit)):
            if not clause:
                continue
            asserted = _QUOTED_SEGMENT.sub('', clause)
            if _FAILS_AT.search(asserted) and _PRESERVATION_WORD.search(asserted):
                findings.append({'spec': spec, 'rule': DONE_WHEN_RULE_FAILS_AT, 'clause': clause, 'symbol': ''})
                continue
            if not _HOLDS_AT.search(asserted):
                continue
            for span in (token.strip() for token in _CODE_SPAN.findall(asserted)):
                if span in symbols:
                    findings.append({'spec': spec, 'rule': DONE_WHEN_RULE_HOLDS_AT, 'clause': clause, 'symbol': span})
    return findings


def cmd_corpus_lint_done_whens(args: argparse.Namespace) -> dict[str, Any]:
    """Flag the two Done-when authoring contradictions across the corpus. Read-only.

    Rule :data:`DONE_WHEN_RULE_FAILS_AT` fires on a Done-when that asks for a
    "fails at" observation of behaviour it also calls still/keeps/unchanged: the
    behaviour is not new, so the criterion cannot be met as written. Rule
    :data:`DONE_WHEN_RULE_HOLDS_AT` fires on a "holds at" Done-when resting on a
    symbol a HYPOTHESIS claim of the same spec also names: the claim is unsettled,
    so the Done-when assumes what the spec has not established.

    ``specs_total``/``specs_scanned``/``specs_with_done_when`` ride with the
    findings so a zero count states which zero it is. A spec with no Done-when at
    all contributes no row, and an unreadable spec is named rather than silently
    skipped.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    root = _epic_root(args.slug, allow_archived=True)
    if not root.is_dir():
        return _error(args.slug, 'not_found', f'epic {args.slug!r} has no store tree')

    spec_paths = _spec_paths(root)
    findings: list[dict[str, str]] = []
    unreadable: list[dict[str, str]] = []
    with_done_when = 0
    for path in spec_paths:
        text, error = _read_spec(path)
        if error or text is None:
            unreadable.append({'spec': path.name, 'error': error or 'unreadable'})
            continue
        if _done_when_units(text):
            with_done_when += 1
        findings.extend(_done_when_findings(path.name, text))

    counts = {rule: sum(1 for finding in findings if finding['rule'] == rule) for rule in DONE_WHEN_RULES}
    return {
        'status': 'success',
        'operation': 'corpus-lint-done-whens',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'specs_total': len(spec_paths),
        'specs_scanned': len(spec_paths) - len(unreadable),
        'specs_with_done_when': with_done_when,
        'unreadable_count': len(unreadable),
        'unreadable': unreadable,
        'findings_count': len(findings),
        'rule_counts': [{'rule': rule, 'count': counts[rule]} for rule in DONE_WHEN_RULES],
        'findings': findings,
    }


def _parse_footprint_paths(raw: str | None) -> frozenset[str]:
    """Normalize the ``--footprint-paths`` CSV into a comparable set.

    Entries are stripped and blank entries are dropped, mirroring
    ``_cmd_reconcile_scope._path_set`` so the two halves of the comparison
    cannot disagree about what a declaration means. A ``None`` or blank input
    establishes an EMPTY footprint — a measured landing that touched nothing —
    never an unmeasured one.
    """
    if not raw:
        return frozenset()
    return frozenset(text for text in (part.strip() for part in raw.split(',')) if text)


def _resolve_footprint_base(base_ref: str) -> dict[str, Any]:
    """Resolve the footprint base anchor to a reported sha without trusting a stale local.

    The base is a remote-tracking ref by default (:data:`CURRENCY_DEFAULT_BASE`).
    A local ref whose ``origin/`` counterpart exists at a different sha is stale:
    the local tip lags the remote, so a footprint diffed against it would silently
    inflate with upstream files. That case reports ``stale: True`` and publishes
    both shas so the caller sees which anchor the counts ride on.

    The ref shape is validated against :data:`_CURRENCY_BASE_RE` before it
    reaches ``git rev-parse`` — resolved ``--verify --end-of-options`` with a
    ``^{commit}`` suffix so the reported sha is exactly one commit object: a
    revision range, an option-like ref, or a non-commit object (such as an
    annotated tag) reports an error rather than multi-line or tag-object
    output. The argv is read-only
    (``rev-parse`` of one or two refs) and never caller-composed beyond the
    validated ref token.
    An unresolvable ref reports an empty sha rather than failing the verb: a
    base that could not be observed is reported, never substituted silently.
    """
    result: dict[str, Any] = {
        'footprint_base_ref': base_ref,
        'footprint_base_sha': '',
        'footprint_base_kind': 'remote-tracking' if base_ref.startswith('origin/') else 'local',
        'footprint_base_stale': False,
    }
    if not _CURRENCY_BASE_RE.match(base_ref):
        result['footprint_base_error'] = f'invalid base ref shape: {base_ref!r}'
        return result
    try:
        completed = subprocess.run(
            ['git', 'rev-parse', '--verify', '--end-of-options', f'{base_ref}^{{commit}}'],
            capture_output=True,
            text=True,
            check=False,
            timeout=_GIT_READ_TIMEOUT_SECONDS,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        result['footprint_base_error'] = f'base ref unresolvable: {exc.__class__.__name__}'
        return result
    if completed.returncode != 0:
        result['footprint_base_error'] = f'git rev-parse {base_ref} exited {completed.returncode}'
        return result
    sha = completed.stdout.strip()
    if not _CURRENCY_SHA_RE.match(sha):
        result['footprint_base_error'] = f'base ref did not resolve to a single commit SHA: {base_ref!r}'
        return result
    result['footprint_base_sha'] = sha
    if not base_ref.startswith('origin/'):
        counterpart = f'origin/{base_ref}'
        try:
            other = subprocess.run(
                ['git', 'rev-parse', '--verify', '--end-of-options', f'{counterpart}^{{commit}}'],
                capture_output=True,
                text=True,
                check=False,
                timeout=_GIT_READ_TIMEOUT_SECONDS,
            )
        except (subprocess.TimeoutExpired, OSError):
            return result
        if other.returncode == 0:
            other_sha = other.stdout.strip()
            if _CURRENCY_SHA_RE.match(other_sha) and other_sha != sha:
                result['footprint_base_stale'] = True
                result['footprint_base_remote_sha'] = other_sha
                result['footprint_base_remote_ref'] = counterpart
    return result


def _currency_compare(footprint: frozenset[str], spec_paths: set[str]) -> dict[str, Any]:
    """Compare one spec's declared paths against the landed footprint by symmetric difference.

    Corpus twin surface: consumes the one shared containment rule hosted in
    ``plan-retrospective/_footprint_resolver.py`` (``declaration_contains`` /
    ``declaration_covers`` / ``symmetric_difference_with_containment``) —
    mirrored here as :func:`_contains` because the orchestrator skill cannot
    import across bundle boundaries, so the body below grades identically
    rather than importing. The ``_cmd_reconcile_scope._compare_pair`` pattern,
    consumed read-only:
    both difference directions are published as named lists with their own
    sizes alongside the pair's symmetric-difference size, and the verdict is
    never inferred from cardinality — an equal-sized but disjoint pair scores
    fully disagreeing. Directory and recursive-glob entries
    resolve by containment with a ``/`` boundary via :func:`_contains` — a
    ``test/`` claim overlaps everything beneath it — so a directory-claiming
    spec is evaluated, never dropped to silence.

    Overlap (the collision signal) is published beside the differences: the
    footprint files the spec covers, by exact match or containment. A landed
    footprint overlapping another spec's declaration reports a collision even
    when the entry-level differences are empty (a footprint file inside a
    directory claim), and an untouched spec reports no overlap (clean) even
    though its sets differ.

    The entry-covering rule itself is :func:`_covers`, shared with the verdict
    staleness derivation so the two surfaces resolve a ``directory`` or
    ``recursive_glob`` claim identically rather than each carrying its own copy.
    """
    overlapping = sorted(path for path in footprint if any(_covers(entry, path) for entry in spec_paths))
    footprint_not_spec = sorted(path for path in footprint if not any(_covers(entry, path) for entry in spec_paths))
    spec_not_footprint = sorted(entry for entry in spec_paths if not any(_covers(entry, path) for path in footprint))
    symmetric_difference_count = len(footprint_not_spec) + len(spec_not_footprint)
    if not footprint and not spec_paths:
        state = CURRENCY_VACUOUS
    elif symmetric_difference_count == 0:
        state = CURRENCY_AGREE
    else:
        state = CURRENCY_DISAGREE
    return {
        'state': state,
        'footprint_not_spec_count': len(footprint_not_spec),
        'spec_not_footprint_count': len(spec_not_footprint),
        'symmetric_difference_count': symmetric_difference_count,
        'footprint_not_spec': footprint_not_spec,
        'spec_not_footprint': spec_not_footprint,
        'overlap_count': len(overlapping),
        'overlapping_files': overlapping,
        'collision': bool(overlapping),
    }


def cmd_corpus_declaration_currency(args: argparse.Namespace) -> dict[str, Any]:
    """Reconcile a landed footprint against OTHER staged specs' declared surfaces.

    The cross-spec direction the single-ledger verbs cannot perform: the landed
    plan's realized footprint (supplied via ``--footprint-paths``, resolved
    upstream through the shared footprint resolver) is compared against every
    OTHER staged spec's declared ``## Expected Surface`` paths by symmetric
    difference in both directions — never by cardinality — with directory and
    recursive-glob claims resolved by containment. Per-spec differences are
    published with the named populations they were computed over (ADR-019).

    A spec whose surface cannot be evaluated (any
    :data:`SURFACE_INDETERMINATE_STATES` member, or an unreadable spec file)
    reports :data:`CURRENCY_UNEVALUATED`: no difference keys and no overlap
    keys are published for it, so it never reads as disjointness. The landed
    plan's own spec is excluded via ``--exclude-spec`` so the verb compares
    against OTHER specs only. The footprint base anchor
    (``--footprint-base``, default :data:`CURRENCY_DEFAULT_BASE`) is resolved
    and reported alongside the counts; a stale local base is flagged, never
    silently trusted.

    Read-only: no spec is written, no verdict is stamped, and the
    manage-references CLI surface is untouched — the comparison half mirrors
    ``_cmd_reconcile_scope`` without calling it.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    root = _epic_root(args.slug, allow_archived=True)
    if not root.is_dir():
        return _error(args.slug, 'not_found', f'epic {args.slug!r} has no store tree')
    footprint = _parse_footprint_paths(getattr(args, 'footprint_paths', None))
    base = getattr(args, 'footprint_base', None) or CURRENCY_DEFAULT_BASE
    base_report = _resolve_footprint_base(str(base))
    repo_root = Path(cwd_checkout_root())
    spec_paths = _spec_paths(root)
    exclude = (getattr(args, 'exclude_spec', None) or '').strip()
    rows: list[dict[str, Any]] = []
    collisions: list[dict[str, Any]] = []
    checked_and_clean: list[str] = []
    could_not_check: list[str] = []
    tally = dict.fromkeys(CURRENCY_STATES, 0)
    specs_excluded_count = 0
    for path in spec_paths:
        if exclude and path.name == exclude:
            specs_excluded_count += 1
            continue
        state, claim = _surface_state(path, repo_root)
        plan_id = claim.plan_id if claim is not None else path.name
        if claim is None or state in SURFACE_INDETERMINATE_STATES:
            tally[CURRENCY_UNEVALUATED] += 1
            could_not_check.append(path.name)
            rows.append(
                {
                    'spec': path.name,
                    'plan_id': plan_id,
                    'derivation_status': state,
                    'state': CURRENCY_UNEVALUATED,
                    'admits_check': False,
                    'footprint_count': len(footprint),
                    'spec_claimed_count': 0,
                }
            )
            continue
        declared = {entry.path for entry in claim.claimed}
        compared = _currency_compare(footprint, declared)
        tally[compared['state']] += 1
        row: dict[str, Any] = {
            'spec': path.name,
            'plan_id': plan_id,
            'derivation_status': state,
            'state': compared['state'],
            'admits_check': True,
            'footprint_count': len(footprint),
            'spec_claimed_count': len(declared),
            'footprint_not_spec_count': compared['footprint_not_spec_count'],
            'spec_not_footprint_count': compared['spec_not_footprint_count'],
            'symmetric_difference_count': compared['symmetric_difference_count'],
            'footprint_not_spec': compared['footprint_not_spec'],
            'spec_not_footprint': compared['spec_not_footprint'],
            'overlap_count': compared['overlap_count'],
            'overlapping_files': compared['overlapping_files'],
            'collision': compared['collision'],
        }
        rows.append(row)
        if compared['collision']:
            collisions.append(
                {
                    'spec': path.name,
                    'overlap_count': compared['overlap_count'],
                    'overlapping_files': compared['overlapping_files'],
                }
            )
        else:
            checked_and_clean.append(path.name)
    compared_count = sum(tally[s] for s in (CURRENCY_AGREE, CURRENCY_DISAGREE, CURRENCY_VACUOUS))
    result: dict[str, Any] = {
        'status': 'success',
        'operation': 'corpus-declaration-currency',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'governing_authority': SURFACE_GOVERNING_AUTHORITY,
        'footprint_count': len(footprint),
        'footprint_paths': sorted(footprint),
        'specs_total': len(spec_paths),
        'specs_excluded': specs_excluded_count,
        'specs_scanned': len(rows),
        'specs_compared': compared_count,
        'specs_unevaluated': tally[CURRENCY_UNEVALUATED],
        'state_tally': [{'state': s, 'count': tally[s]} for s in CURRENCY_STATES],
        'specs': rows,
        'collision_detected': bool(collisions),
        'collision_count': len(collisions),
        'collisions': collisions,
        'checked_and_clean_count': len(checked_and_clean),
        'checked_and_clean': sorted(checked_and_clean),
        'could_not_check_count': len(could_not_check),
        'could_not_check': sorted(could_not_check),
    }
    result.update(base_report)
    return result


def _spec_pointers(text: str) -> set[str]:
    """Extract the normalized orchestrator spec pointers named in ``text``."""
    return {f'{match.group("slug")}/plans/{match.group("spec")}' for match in SPEC_POINTER_RE.finditer(text)}


def _own_pointer(slug: str, spec_name: str) -> str:
    """The root-agnostic origin id of one spec in one epic."""
    return f'{slug}/plans/{spec_name}'


def _parse_claim_section(lines: list[str]) -> dict[str, Any]:
    """Read the ``## Claim Labels`` section in ONE walk: its state AND its claims.

    Returns ``state`` (a member of :data:`CLAIM_SECTION_STATES`), ``claims`` (the
    top-level claim bullets), ``first_line`` (the section body's first non-blank
    unfenced line, quoted), ``section_verdict_line`` / ``section_verdict_text``
    (the SECTION-scoped verdict bullet, else ``-1`` / ``''``) and ``body_start``
    (the line index immediately after the heading — the section-scoped insertion
    point — else ``-1``).

    Both readings come out of the SAME :func:`_fenced_mask` + :func:`_section_span`
    walk, so the state and the claim list cannot disagree and the corpus is never
    walked twice. Reporting the state is what separates the two structurally
    different documents that a bare zero-length claim list used to collapse: a
    spec carrying no claim section at all, and a spec whose section is present but
    authored as a table or as prose. Collapsed, the second one reads as a
    legitimately empty population — a vacuous pass at every consumer.

    The discrimination rule is deliberately conservative:

    * ``absent`` — :func:`_section_span` finds no heading.
    * ``empty`` — the body carries no non-blank UNFENCED line.
    * ``unreadable`` — the body carries non-blank unfenced content but yields zero
      top-level claim bullets.
    * ``parsed`` — at least one claim bullet was found.

    A body whose only non-blank content sits inside a fence is therefore ``empty``
    and not ``unreadable``, because the parser deliberately never reads a fenced
    ``- item`` as a claim; that residue is measured from outside this function
    rather than guessed at here.

    A claim is a TOP-LEVEL ``- `` bullet. Its verdict is the NESTED child bullet
    whose text begins with :data:`VERDICT_PREFIX` — association is by nesting,
    never by ordinal position, so inserting or reordering a claim never re-binds
    an existing verdict to a different claim. Each claim carries ``block_end``:
    the insertion point for a new verdict bullet, one past the claim's own wrapped
    text lines and before any further bullet, trailing blank lines excluded.

    A TOP-LEVEL bullet beginning with :data:`VERDICT_PREFIX` is NOT a claim — it
    is the section-scoped verdict, recorded apart and excluded from ``claims``, so
    ``--claim-index`` ordinals are unaffected by its presence. A top-level bullet
    whose text starts with ``⚙️`` is likewise NOT a claim — it is an operational
    note, excluded from ``claims`` so interleaved operational bullets do not shift
    later claim ordinals. ``first_line`` is
    the body's first line AS AUTHORED, so after a section-scoped stamp it quotes
    that verdict bullet rather than the offending prose: by then the diagnostic
    value has moved to the section verdict being present.

    Fenced lines are skipped on every scan: a ``- item`` inside a fenced example is
    not a claim, and a ``#`` comment inside one does not end the section.
    Admitting either would shift every later ``--claim-index`` and understate
    ``claims_total``.
    """
    fenced = _fenced_mask(lines)
    start, end = _section_span(lines, CLAIM_LABELS_HEADING_RE, fenced)
    if start < 0:
        return {
            'state': CLAIM_SECTION_ABSENT,
            'claims': [],
            'first_line': '',
            'section_verdict_line': -1,
            'section_verdict_text': '',
            'body_start': -1,
        }
    claims: list[dict[str, Any]] = []
    first_line = ''
    has_content = False
    section_verdict_line = -1
    section_verdict_text = ''
    for index in range(start, end):
        if fenced[index] or not lines[index].strip():
            continue
        if not has_content:
            first_line = lines[index].strip()
        has_content = True
        match = _BULLET_RE.match(lines[index])
        if match is None:
            continue
        indent = match.group('indent')
        text = match.group('text').strip()
        if not indent:
            if text.startswith(VERDICT_PREFIX):
                if section_verdict_line < 0:
                    section_verdict_line = index
                    section_verdict_text = text
                continue
            if text.startswith('⚙️'):
                continue
            claims.append(
                {
                    'index': len(claims),
                    'line': index,
                    'indent': indent,
                    'text': text,
                    'block_end': _claim_block_end(lines, index, end, fenced),
                    'verdict_line': -1,
                    'verdict_text': '',
                }
            )
        elif claims and text.startswith(VERDICT_PREFIX) and claims[-1]['verdict_line'] < 0:
            claims[-1]['verdict_line'] = index
            claims[-1]['verdict_text'] = text
    if claims:
        state = CLAIM_SECTION_PARSED
    elif has_content:
        state = CLAIM_SECTION_UNREADABLE
    else:
        state = CLAIM_SECTION_EMPTY
    return {
        'state': state,
        'claims': claims,
        'first_line': first_line,
        'section_verdict_line': section_verdict_line,
        'section_verdict_text': section_verdict_text,
        'body_start': start,
    }


def _claim_block_end(lines: list[str], claim_line: int, section_end: int, fenced: list[bool] | None = None) -> int:
    """One past the claim bullet's own text block — the verdict insertion point.

    The bullet/heading terminators are tested against the fence mask, so a fenced
    example nested under a claim does not end the claim's block early and place
    the verdict bullet inside the fence.
    """
    if fenced is None:
        fenced = _fenced_mask(lines)
    end = claim_line + 1
    while end < section_end:
        if not fenced[end] and (_BULLET_RE.match(lines[end]) or _HEADING_RE.match(lines[end])):
            break
        end += 1
    while end > claim_line + 1 and not lines[end - 1].strip():
        end -= 1
    return end


def _parse_verdict_text(text: str) -> dict[str, str] | None:
    """Parse one ``verdict:`` bullet body, or ``None`` when it does not conform.

    The parse rule both sides use: split on ``' | '`` with at most four splits,
    yielding five parts, so ``evidence`` is the fifth part and therefore the
    whole remainder of the line. Returning ``None`` is what makes a malformed
    bullet ``indeterminate`` at the caller instead of silently admitting it.
    """
    parts = text.split(VERDICT_SEPARATOR, VERDICT_MAX_SPLITS)
    if len(parts) != len(VERDICT_KEYS):
        return None
    parsed: dict[str, str] = {}
    for key, part in zip(VERDICT_KEYS, parts, strict=True):
        prefix = f'{key}:'
        if not part.startswith(prefix):
            return None
        parsed[key] = part[len(prefix) :].strip()
    if _invalid_verdict_values(parsed):
        return None
    return parsed


def _invalid_verdict_values(parsed: dict[str, str]) -> bool:
    """True when a parsed verdict violates the grammar's value rules."""
    return (
        parsed['verdict'] not in VERDICT_VALUES
        or parsed['rescoped'] not in RESCOPED_VALUES
        or (parsed['verdict'] != CONTRADICTED and parsed['rescoped'] != NOT_APPLICABLE)
        or not _CHECKED_AT_RE.match(parsed['checked_at'])
        or not parsed['by']
        or not parsed['evidence']
    )


def _format_verdict_line(values: dict[str, str]) -> str:
    """Format the verdict body. The ONLY formatter of this line in the tree."""
    return VERDICT_SEPARATOR.join(f'{key}: {values[key]}' for key in VERDICT_KEYS)


def _admits(verdict: str, rescoped: str) -> bool:
    """The admission predicate: block iff ``contradicted`` AND ``rescoped: no``.

    Every other settled state admits — an absent field is an open clause, and an
    ``unverifiable`` verdict is an unreached population, not a refutation.
    """
    return not (verdict == CONTRADICTED and rescoped == BLOCKING_RESCOPED)


def _head_unchanged(head: str, checked_at: str) -> bool:
    """Whether the verdict's anchor names the tree HEAD currently points at.

    Pure, and deliberately so. The anchor reaching this test has ALREADY been
    resolved to a full sha by :func:`_row_staleness` through
    :func:`_resolve_anchor_sha`, so on the production path this prefix match IS an
    equality. The prefix form survives only because the function is pure and must
    accept whatever its caller hands it — a unit-test caller legitimately passes a
    grammar-shaped abbreviation, and narrowing the comparison here would push the
    resolution into a function that is defined by having no git.

    The hazard that resolution closes was fail-OPEN, which is why it is closed at
    the caller rather than tolerated: an anchor abbreviating a DIFFERENT commit
    that shares a prefix with HEAD passed this test, and because
    :func:`classify_staleness` consults it FIRST, nothing downstream ever got to
    report the abbreviation as ambiguous.

    An unreadable HEAD and an UNRESOLVED anchor are both the empty string, and
    neither is a match. Nothing was observed, so nothing is proven unchanged, and
    the caller falls through to the fail-closed branches rather than reading an
    unobservable tip — or an anchor git refused — as a quiet "still current".
    """
    return bool(head) and bool(checked_at) and head.startswith(checked_at)


def _needs_tree_diff(head: str, checked_at: str, derivation_status: str) -> bool:
    """Whether the two branches ABOVE the diff both decline to settle the basis.

    :func:`classify_staleness` consults ``changed_paths`` only past those two
    gates, so a caller resolves the diff lazily behind this same predicate and the
    git call is never issued for a row whose basis is already decided. Derived
    from the classifier's own two conditions rather than restated, so the lazy
    gate cannot drift out of step with the order the classifier applies.
    """
    return not _head_unchanged(head, checked_at) and derivation_status not in SURFACE_INDETERMINATE_STATES


def classify_staleness(
    head: str,
    checked_at: str,
    derivation_status: str,
    declared_paths: Collection[str],
    changed_paths: Collection[str] | None,
) -> tuple[bool, str, list[str]]:
    """Classify one verdict's staleness against its spec's DECLARED surface.

    Pure: no git, no filesystem, no spec read. The caller supplies the resolved
    anchor sha, the resolved derivation status, the resolved declaration and the
    resolved tree difference; this function owns only the stale-or-not decision,
    so it is unit-testable without a worktree — the
    ``verdict_currency.classify_advance`` split. The anchor is on that list
    because the grammar admits an ABBREVIATION, and only git can say which commit
    one names: :func:`_row_staleness` resolves it through
    :func:`_resolve_anchor_sha` before this function is called, so the
    ``head_unchanged`` branch below compares two full shas rather than testing a
    prefix that a different commit could satisfy.

    The branch order is the contract. ``head_unchanged`` is decided FIRST, before
    the declaration or the difference is consulted at all, so an unmoved HEAD
    settles correctly even for a spec whose surface could not be resolved.
    Everything past it fails CLOSED: an uncomparable surface and an uncomputable
    difference both report ``stale: true``, because neither is evidence that
    nothing moved.

    Args:
        head: The current HEAD sha, or the empty string when it could not be read.
        checked_at: The verdict's anchor, ALREADY RESOLVED by the caller to a full
            sha — or the empty string when it could not be resolved at all (an
            ambiguous abbreviation, an object git does not know, an unobservable
            git). The empty string matches no HEAD, so an unresolved anchor falls
            through to the fail-closed branches instead of settling
            ``head_unchanged``. A direct caller may still pass a grammar-shaped
            7-40 hex prefix; this function issues no git either way.
        derivation_status: The spec's :data:`SURFACE_STATES` member, resolved
            through the single sanctioned reader via :func:`_surface_state`.
        declared_paths: The entries that spec's ``## Expected Surface`` resolves
            to. Consulted only when ``derivation_status`` admits comparison.
        changed_paths: Repo-relative paths differing between the ``checked_at``
            tree and the HEAD tree. ``None`` means the difference could NOT be
            computed, which is not an empty difference and never reads as one.

    Returns:
        A ``(stale, basis, matched_paths)`` triple. ``basis`` is a member of
        :data:`STALENESS_BASES`; ``matched_paths`` is non-empty only on
        :data:`STALENESS_SURFACE_TOUCHED`, where it names the evidence for the
        stale reading so the verdict is substantiated rather than asserted.
    """
    if _head_unchanged(head, checked_at):
        return False, STALENESS_HEAD_UNCHANGED, []
    if derivation_status in SURFACE_INDETERMINATE_STATES:
        return True, STALENESS_SURFACE_NOT_DECLARATIVE, []
    if changed_paths is None:
        return True, STALENESS_DIFF_UNAVAILABLE, []
    matched = sorted({path for path in changed_paths if any(_covers(entry, path) for entry in declared_paths)})
    if matched:
        return True, STALENESS_SURFACE_TOUCHED, matched
    return False, STALENESS_SURFACE_UNCHANGED, []


@dataclass
class _StalenessContext:
    """One spec's staleness inputs, resolved ONCE and shared by all its rows.

    ``cmd_corpus_verdicts`` walks every spec times every claim, so resolving the
    declared surface per ROW would re-run ``classify_spec`` once per claim, and
    resolving the anchor or the tree difference per row would issue one git
    subprocess per claim. The surface is therefore resolved once per SPEC in
    :func:`_spec_staleness_context`, and BOTH git caches are shared across the
    WHOLE run keyed by the anchor — so each of the two reads is issued at most
    once per DISTINCT anchor, however many rows cite it.

    The two caches are separate mappings because they answer different questions
    and hold different value types: ``anchor_cache`` maps an anchor AS WRITTEN to
    the full sha it names (or ``None``), and ``diff_cache`` maps a RESOLVED sha to
    the tree difference against HEAD (or ``None``). Keying the second on the
    resolved sha is what makes two specs abbreviating the same commit differently
    share one diff rather than issue two.

    Both are deliberately mutable mappings owned by the caller rather than
    per-context fields: specs routinely share an anchor (one re-grounding pass
    stamps the corpus at one commit), and a per-spec cache would re-issue that one
    resolution and that one diff for every spec in the corpus.
    """

    head: str
    derivation_status: str
    declared_paths: frozenset[str]
    diff_cache: dict[str, list[str] | None]
    anchor_cache: dict[str, str | None]

    def resolved_anchor(self, checked_at: str) -> str | None:
        """The memoized FULL sha one anchor names, or ``None`` when it names none.

        Keyed by the anchor AS WRITTEN, because that is what varies across rows;
        the resolution itself is :func:`_resolve_anchor_sha`. The ``None`` is
        cached alongside a real answer for the same reason the diff's is: an
        anchor git refuses is refused for every row that cites it, so re-issuing
        the failing command per row would buy nothing but subprocesses.
        """
        if checked_at not in self.anchor_cache:
            self.anchor_cache[checked_at] = _resolve_anchor_sha(checked_at)
        return self.anchor_cache[checked_at]

    def changed_paths(self, checked_at: str) -> list[str] | None:
        """The memoized tree difference for one RESOLVED anchor, or ``None`` if unanswerable.

        The ``None`` is cached alongside a real answer on purpose: a sha git
        cannot diff fails for every row that cites it, so re-issuing the failing
        command per row would buy nothing but subprocesses.
        """
        if checked_at not in self.diff_cache:
            self.diff_cache[checked_at] = _git_tree_diff(checked_at, self.head)
        return self.diff_cache[checked_at]


def _spec_staleness_context(
    spec_path: Path,
    repo_root: Path,
    head: str,
    diff_cache: dict[str, list[str] | None],
    anchor_cache: dict[str, str | None],
) -> _StalenessContext:
    """Resolve ONE spec's declared surface once, for every row that spec contributes.

    Routes through the existing :func:`_surface_state` seam — and therefore through
    ``epic_spec_parser.classify_spec``, the marketplace's single reader of
    ``## Expected Surface`` — so the verdicts path introduces no second parse of
    that section and reports the same ``derivation_status`` vocabulary
    ``corpus surfaces`` and ``corpus declaration-currency`` already publish.
    """
    state, claim = _surface_state(spec_path, repo_root)
    return _StalenessContext(
        head=head,
        derivation_status=state,
        declared_paths=frozenset(_claimed_paths(claim)),
        diff_cache=diff_cache,
        anchor_cache=anchor_cache,
    )


def _row_staleness(context: _StalenessContext, checked_at: str) -> tuple[bool, str, list[str]]:
    """Resolve the anchor, then the tree difference lazily, then classify.

    Mirrors ``verdict_currency.classify_step``: the impure resolution lives here
    and the decision lives in the pure :func:`classify_staleness`, so the decision
    stays testable without a worktree and each git call is issued only when the
    classifier would actually consult it. The anchor is resolved to a full sha
    FIRST — before ``_needs_tree_diff`` is even consulted — because an
    unresolved anchor must never reach ``changed_paths``: diffing against an
    anchor git itself refused would issue a git call with no base to diff from.
    An unresolved anchor (``None``) becomes the empty string, which
    ``_head_unchanged`` and ``classify_staleness`` both already treat as "not a
    match" / "nothing was compared".
    """
    resolved_at = context.resolved_anchor(checked_at)
    changed = (
        context.changed_paths(resolved_at)
        if resolved_at and _needs_tree_diff(context.head, resolved_at, context.derivation_status)
        else None
    )
    return classify_staleness(
        context.head,
        resolved_at or '',
        context.derivation_status,
        context.declared_paths,
        changed,
    )


def _verdict_row(
    spec_name: str,
    claim: dict[str, Any],
    line: str,
    context: _StalenessContext,
    scope: str = SCOPE_CLAIM,
    synthesised: bool = False,
) -> dict[str, Any]:
    """Build one ``verdicts`` payload row. The SOLE row constructor.

    ``scope`` says what the row is addressed by (:data:`SCOPE_CLAIM` or
    :data:`SCOPE_SECTION`) and ``synthesised`` whether the row stands in for a
    verdict that was never written. Every row carries both keys, so a consumer
    reads provenance from ``synthesised`` rather than inferring it from a
    sentinel elsewhere in the row.

    The indeterminate shape is the base: a ``verdict_text`` that does not parse —
    including the empty one a synthesised row passes — leaves the five grammar
    keys blank, ``verdict`` at :data:`VERDICT_INDETERMINATE` and ``admits``
    false, so an unparseable bullet is never silently admitted and never dropped.
    Its ``staleness_basis`` is seeded :data:`STALENESS_VERDICT_UNPARSED` in that
    same base shape rather than left to default: the row has no anchor sha, so no
    staleness was computed for it, and a bare ``stale: false`` beside every
    computed one would be indistinguishable from a checked negative.

    ``context`` carries the spec's once-resolved declared surface and the run's
    shared tree-diff cache (:class:`_StalenessContext`); ``stale`` is derived from
    THAT rather than from a bare HEAD inequality, and the basis it was derived on
    rides beside it. ``admits`` is untouched by any of this — staleness stays
    reported-only and never reaches the admission predicate.
    """
    row = {
        'spec': spec_name,
        'claim_index': claim['index'],
        'scope': scope,
        'synthesised': synthesised,
        'verdict': VERDICT_INDETERMINATE,
        'checked_at': '',
        'by': '',
        'rescoped': '',
        'evidence': '',
        'admits': False,
        'stale': False,
        'staleness_basis': STALENESS_VERDICT_UNPARSED,
        'staleness_matched_paths': '',
        'line': line,
    }
    parsed = _parse_verdict_text(str(claim['verdict_text']))
    if parsed is None:
        return row
    row.update(parsed)
    row['admits'] = _admits(parsed['verdict'], parsed['rescoped'])
    stale, basis, matched = _row_staleness(context, parsed['checked_at'])
    row['stale'] = stale
    row['staleness_basis'] = basis
    row['staleness_matched_paths'] = _OVERLAP_JOIN.join(matched)
    return row


def _spec_verdict_rows(
    spec_name: str,
    lines: list[str],
    section: dict[str, Any],
    context: _StalenessContext,
) -> list[dict[str, Any]]:
    """Every payload row one spec contributes: its claim rows, then AT MOST one section row.

    The section row has two mutually exclusive causes, which is what makes "at
    most one" structural rather than asserted. A section carrying a top-level
    verdict bullet contributes that bullet, read through the SAME
    :func:`_verdict_row` path as any claim so the admission table applies to it
    unchanged. An ``unreadable`` section carrying NO such bullet instead
    contributes one SYNTHESISED row — the only row in the payload not derived
    from a verdict bullet on disk — which comes out
    :data:`VERDICT_INDETERMINATE` with ``admits: false`` and therefore counts
    into ``blocking_count``, so a section the parser could not read can no longer
    pass a gate by contributing nothing at all. That synthesised row carries the
    section's ``first_line`` in its ``line`` field, so a shortfall reason naming
    the unreadable section is derivable from the blocking row alone — without
    joining the sibling ``unreadable_claim_sections[]`` list and without an
    author hand-typing the quoted line.

    An ``empty`` or ``absent`` section contributes no section row: it is a
    legitimately empty population, not an unread one, and blocking it would make
    the gate fire on every spec that declares no claims.

    Every row this spec contributes shares ONE :class:`_StalenessContext`, so the
    spec's declared surface is resolved once no matter how many claims it carries.
    """
    rows = [
        _verdict_row(spec_name, claim, lines[claim['verdict_line']].strip(), context)
        for claim in section['claims']
        if claim['verdict_line'] >= 0
    ]
    verdict_line = int(section['section_verdict_line'])
    if verdict_line >= 0:
        rows.append(
            _verdict_row(
                spec_name,
                {'index': NO_CLAIM_INDEX, 'verdict_text': section['section_verdict_text']},
                lines[verdict_line].strip(),
                context,
                scope=SCOPE_SECTION,
            )
        )
    elif section['state'] == CLAIM_SECTION_UNREADABLE:
        rows.append(
            _verdict_row(
                spec_name,
                {'index': NO_CLAIM_INDEX, 'verdict_text': ''},
                str(section['first_line']),
                context,
                scope=SCOPE_SECTION,
                synthesised=True,
            )
        )
    return rows


def cmd_corpus_enumerate(args: argparse.Namespace) -> dict[str, Any]:
    """Reconcile the queue rows against the spec files, in BOTH directions.

    The enumeration authority is the queue as the ledger module assembles it
    from ``queue/{PLAN-ID}.json`` — never a ``plans/`` directory glob, which
    would return a different set the moment a spec is staged without a row (or a
    row recorded without a spec). The two directions are separate fields with
    separate causes: ``rows_without_spec`` (a queue row whose spec file is
    absent) and ``specs_without_row`` (a spec file with no queue row) are never
    collapsed into one symmetric-difference count. A row file that could not be
    read is named in ``unreadable_rows`` and counted in ``unreadable_row_count``,
    because an unread row is neither reconciled nor orphaned.

    Every count rides with the population it was computed over, so no figure is
    publishable without its denominator. Read-only: resolves through the
    archived read-fallback and writes nothing. A monolithic-layout ledger is
    refused with ``legacy_layout``.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    ledger = _read_ledger(args.slug, allow_archived=True)
    refusal = _ledger_refusal(args.slug, ledger)
    if refusal is not None:
        return refusal
    unreadable_rows = _unreadable_row_names(ledger)
    root = _epic_root(args.slug, allow_archived=True)
    rows = _ordered_plans(ledger.document)
    specs = _spec_paths(root)
    matched: set[Path] = set()
    row_records: list[dict[str, Any]] = []
    rows_without_spec: list[dict[str, str]] = []
    deliverable_tally = dict.fromkeys(DELIVERABLE_STATES, 0)
    for row in rows:
        plan_id = str(row.get('id', ''))
        row_status = str(row.get('status', ''))
        spec = next((path for path in specs if _spec_matches_row(path, plan_id)), None) if plan_id else None
        if spec is not None:
            matched.add(spec)
            facts = read_spec_facts(spec)
            deliverable_count: int | None = facts.deliverable_count
            deliverable_status: str = facts.deliverable_status
            dependency_status: str = facts.dependency_status
            dependencies: list[str] = list(facts.dependencies)
            deliverable_tally[deliverable_status] += 1
        else:
            rows_without_spec.append({'id': plan_id, 'status': row_status})
            deliverable_count = None
            deliverable_status = ''
            dependency_status = ''
            dependencies = []
        row_records.append(
            {
                'id': plan_id,
                'status': row_status,
                'spec': spec.name if spec is not None else '',
                'excluded_reason': RUNNING_STATUS if row_status == RUNNING_STATUS else '',
                'deliverable_count': deliverable_count,
                'deliverable_status': deliverable_status,
                'dependency_status': dependency_status,
                'dependencies': dependencies,
            }
        )
    unreadable = [
        {'spec': spec.name, 'error': error} for spec, error in ((spec, _read_spec(spec)[1]) for spec in specs) if error
    ]
    tally = Counter(record['status'] for record in row_records)
    return {
        'status': 'success',
        'operation': 'corpus-enumerate',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'rows_total': len(rows),
        'rows_scanned': sum(1 for record in row_records if record['id']),
        'specs_total': len(specs),
        'specs_scanned': len(specs) - len(unreadable),
        'status_tally': [{'status': name, 'count': count} for name, count in sorted(tally.items())],
        'rows': row_records,
        'deliverable_specs_scanned': sum(1 for record in row_records if record['deliverable_status']),
        'deliverable_state_tally': [
            {'deliverable_status': state, 'count': deliverable_tally[state]} for state in DELIVERABLE_STATES
        ],
        'rows_without_spec_count': len(rows_without_spec),
        'rows_without_spec': rows_without_spec,
        'specs_without_row_count': sum(1 for spec in specs if spec not in matched),
        'specs_without_row': [spec.name for spec in specs if spec not in matched],
        'unreadable_count': len(unreadable),
        'unreadable': unreadable,
        'unreadable_row_count': len(unreadable_rows),
        'unreadable_rows': unreadable_rows,
    }


DEPENDENCY_STATE_NO_ROW = 'no_such_row'
DEPENDENCY_STATE_UNREADABLE = 'unreadable'
DEPENDENCY_STATE_VOCABULARY = (*sorted(VALID_STATUS_VOCABULARY), DEPENDENCY_STATE_NO_ROW, DEPENDENCY_STATE_UNREADABLE)

#: How a dependency's state was obtained. ``none`` pairs only with a
#: ``no_such_row`` or ``unreadable`` state, never with a real status.
DEPENDENCY_ROW_LIVE = 'live'
DEPENDENCY_ROW_ARCHIVED = 'archived'
DEPENDENCY_ROW_NONE = 'none'
DEPENDENCY_ROW_SOURCES = (DEPENDENCY_ROW_LIVE, DEPENDENCY_ROW_ARCHIVED, DEPENDENCY_ROW_NONE)

#: The admission outcome of one spec's dependency declaration.
DEPENDENCY_ADMITTED = 'admitted'
DEPENDENCY_BLOCKED = 'blocked'
DEPENDENCY_INDETERMINATE = 'indeterminate'
DEPENDENCY_ADMISSION_STATES = (DEPENDENCY_ADMITTED, DEPENDENCY_BLOCKED, DEPENDENCY_INDETERMINATE)


def _dependency_state(
    plan_id: str,
    live_rows: dict[str, str],
    archived_rows: dict[str, str] | None,
    unreadable_ids: frozenset[str] = frozenset(),
) -> tuple[str, str]:
    """Resolve one declared dependency to ``(state, row_source)``.

    A live row's status wins. Otherwise the archived row's status is used.
    A row found in neither is ``no_such_row`` UNLESS ``queue/archive/`` could
    not be listed (``archived_rows`` is ``None``) or the id names a row file the
    ledger could not READ (``unreadable_ids``), in which case the absence cannot
    be proven and the state is ``unreadable`` — never ``no_such_row``
    (ADR-019). A status outside the vocabulary is ``unreadable`` for the same
    reason: the ledger's unreadable rows are absent from ``plans`` precisely so
    that absence is not read as "no such row".
    """
    if plan_id in live_rows:
        status = live_rows[plan_id]
        return (status if status in VALID_STATUS_VOCABULARY else DEPENDENCY_STATE_UNREADABLE, DEPENDENCY_ROW_LIVE)
    if plan_id in unreadable_ids:
        return DEPENDENCY_STATE_UNREADABLE, DEPENDENCY_ROW_NONE
    archived = archived_rows if archived_rows is not None else {}
    if plan_id in archived:
        status = archived[plan_id]
        return (
            status if status in VALID_STATUS_VOCABULARY else DEPENDENCY_STATE_UNREADABLE,
            DEPENDENCY_ROW_ARCHIVED,
        )
    if archived_rows is None:
        return DEPENDENCY_STATE_UNREADABLE, DEPENDENCY_ROW_NONE
    return DEPENDENCY_STATE_NO_ROW, DEPENDENCY_ROW_NONE


def _unreadable_row_ids(rows: tuple[dict[str, str], ...]) -> frozenset[str]:
    """The plan ids of row files a read could not decode, keyed by file stem."""
    return frozenset(Path(str(entry.get('file', ''))).stem for entry in rows if str(entry.get('file', '')))


def cmd_corpus_dependencies(args: argparse.Namespace) -> dict[str, Any]:
    """Publish every spec's declared dependencies with each one's current state.

    The read the fourth ``next`` admission test decides on, so the verdict is a
    parser decision with a stated population rather than a reader's judgement
    over sequencing prose. For each staged spec it resolves the ``- Depends on:``
    bullet through the shared reader, then places each declared plan id in the
    live queue, the queue archive, or neither.

    Admission fails closed (ADR-019):
    - ``admitted`` only when every declared dependency is a row whose status is
      in :data:`SHIPPED_PLAN_STATUSES`, or when the spec declares no dependency;
    - ``blocked`` when a dependency's row exists at any other status, with a
      reason naming that plan;
    - ``indeterminate`` when the declaration could not be read, a declared
      dependency has no row, or the archive could not be listed. An unread
      declaration's reason names the spec and the line the reader refused.

    Read-only. Every count rides with the population it was computed over.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    ledger = _read_ledger(args.slug, allow_archived=True)
    refusal = _ledger_refusal(args.slug, ledger)
    if refusal is not None:
        return refusal
    root = _epic_root(args.slug, allow_archived=True)
    live_rows = {
        str(row.get('id', '')): str(row.get('status', ''))
        for row in _ordered_plans(ledger.document)
        if str(row.get('id', ''))
    }
    archived_read = read_archived_rows(root)
    archived_rows: dict[str, str] | None = None
    if archived_read.state != QUEUE_UNLISTABLE:
        archived_rows = {
            str(row.get('id', '')): str(row.get('status', '')) for row in archived_read.rows if str(row.get('id', ''))
        }
    unreadable_ids = _unreadable_row_ids(ledger.unreadable_rows) | _unreadable_row_ids(archived_read.unreadable_rows)
    specs = _spec_paths(root)
    rows: list[dict[str, Any]] = []
    dependency_tally = dict.fromkeys(DEPENDENCY_STATES, 0)
    admission_tally = dict.fromkeys(DEPENDENCY_ADMISSION_STATES, 0)
    state_tally = dict.fromkeys(DEPENDENCY_STATE_VOCABULARY, 0)
    dependencies_total = 0
    for spec in specs:
        facts = read_spec_facts(spec)
        dependency_tally[facts.dependency_status] += 1
        dependencies: list[dict[str, str]] = []
        blocking: list[dict[str, str]] = []
        indeterminate = facts.dependency_status == DEPENDENCY_UNREADABLE
        for dependency_id in facts.dependencies:
            state, row_source = _dependency_state(dependency_id, live_rows, archived_rows, unreadable_ids)
            dependencies_total += 1
            state_tally[state] += 1
            entry = {'plan_id': dependency_id, 'state': state, 'row_source': row_source}
            dependencies.append(entry)
            if state in (DEPENDENCY_STATE_NO_ROW, DEPENDENCY_STATE_UNREADABLE):
                indeterminate = True
            elif state not in SHIPPED_PLAN_STATUSES:
                blocking.append(entry)
        if facts.dependency_status == DEPENDENCY_UNREADABLE:
            admission = DEPENDENCY_INDETERMINATE
            reason = f'dependency declaration unreadable in {spec.name}'
            if facts.dependency_refusal:
                # The reader names the line it refused and why; the reason
                # carries it so the author is pointed at the line to correct.
                reason = f'{reason} — {facts.dependency_refusal}'
        elif indeterminate:
            missing = [entry['plan_id'] for entry in dependencies if entry['state'] == DEPENDENCY_STATE_NO_ROW]
            if missing:
                reason = 'dependency has no row: ' + _OVERLAP_JOIN.join(missing)
            elif archived_rows is None:
                reason = 'dependency state indeterminate — the queue archive could not be listed'
            else:
                unreadable_dependencies = [
                    entry['plan_id'] for entry in dependencies if entry['state'] == DEPENDENCY_STATE_UNREADABLE
                ]
                reason = 'dependency state unreadable: ' + _OVERLAP_JOIN.join(unreadable_dependencies)
            admission = DEPENDENCY_INDETERMINATE
        elif blocking:
            admission = DEPENDENCY_BLOCKED
            reason = 'depends on ' + ', '.join(f'{entry["plan_id"]} at {entry["state"]}' for entry in blocking)
        else:
            admission = DEPENDENCY_ADMITTED
            reason = ''
        admission_tally[admission] += 1
        rows.append(
            {
                'plan_id': plan_id_of(spec.name),
                'spec': spec.name,
                'dependency_status': facts.dependency_status,
                'dependencies': dependencies,
                'admission': admission,
                'reason': reason,
            }
        )
    return {
        'status': 'success',
        'operation': 'corpus-dependencies',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'governing_authority': SURFACE_GOVERNING_AUTHORITY,
        'specs_total': len(specs),
        'specs_scanned': len(rows),
        'dependencies_total': dependencies_total,
        'dependency_state_tally': [
            {'state': state, 'count': state_tally[state]} for state in DEPENDENCY_STATE_VOCABULARY
        ],
        'dependency_status_tally': [
            {'dependency_status': state, 'count': dependency_tally[state]} for state in DEPENDENCY_STATES
        ],
        'admission_tally': [
            {'admission': state, 'count': admission_tally[state]} for state in DEPENDENCY_ADMISSION_STATES
        ],
        'specs': rows,
    }


# --- corpus append-deliverable ------------------------------------------------
#
# The verb that adds ONE deliverable to a STAGED spec. Everything it appends is
# DATA read from a staged file — never a shell argument — and the spec is written
# in one atomic replace only after every refusal has been checked.

#: A Done-when unit opens with its label (italic/bold forms the corpus writes) or
#: with a heading that names it. The locator is tolerant of both, and of the
#: label opening a paragraph that wraps across several lines.
_APPEND_DONE_WHEN_LABEL_RE = re.compile(r'^[*_ \t]{0,4}done[\s-]+when\b', re.IGNORECASE)
_APPEND_DONE_WHEN_HEADING_RE = re.compile(r'^ {0,3}#{1,6}[ \t]+.*done[\s-]+when', re.IGNORECASE)

#: The child-line indentation a numbered deliverable's `Skills:` / `Persona:`
#: lines carry, matching the template.
_DELIVERABLE_CHILD = '   '

#: Every CommonMark bullet marker, for the cosmetic "is the previous line a
#: list item" check the appended surface bullets use. The reader honours all
#: three, so the check must too.
_ANY_BULLET_RE = re.compile(r'^[ \t]*[-+*][ \t]+')

#: Markdown blocks that interrupt a list item's paragraph instead of continuing it.
_THEMATIC_BREAK_RE = re.compile(r'^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$')
_BLOCKQUOTE_RE = re.compile(r'^ {0,3}>')


def _load_deliverable_payload(file_path: Path) -> tuple[dict[str, Any] | None, str]:
    """Read and validate the staged deliverable file, returning ``(payload, reason)``.

    The payload is a JSON object carrying ``title`` (non-empty), ``surface`` (a
    non-empty list of paths, each a string or an object with ``path`` and an
    optional ``intent``), and ``done_when`` (non-empty). ``skills`` (a list of
    notations) and ``persona`` are optional. A file that cannot be read or does
    not match this shape returns ``(None, reason)`` with a specific reason, never
    a partially accepted payload.
    """
    try:
        data = json.loads(file_path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None, 'file_not_found'
    except (OSError, ValueError):
        return None, 'unreadable'
    if not isinstance(data, dict):
        return None, 'not_an_object'
    title = data.get('title')
    if not isinstance(title, str) or not title.strip():
        return None, 'missing_title'
    if title.splitlines() != [title]:
        return None, 'invalid_title'
    raw_surface = data.get('surface')
    if not isinstance(raw_surface, list) or not raw_surface:
        return None, 'missing_surface'
    entries: list[dict[str, str]] = []
    seen: dict[str, int] = {}
    for item in raw_surface:
        if isinstance(item, str):
            path, intent = item.strip(), INTENT_REWRITE
        elif isinstance(item, dict) and isinstance(item.get('path'), str):
            path, intent = item['path'].strip(), str(item.get('intent', INTENT_REWRITE))
        else:
            return None, 'invalid_surface_entry'
        if not path or path.splitlines() != [path] or '`' in path or APPEND_MARKER.casefold() in path.casefold():
            return None, 'invalid_surface_entry'
        if intent not in (INTENT_REWRITE, INTENT_APPEND):
            return None, 'invalid_intent'
        if path in seen:
            # The more cautious intent wins, matching the reader's own
            # path-conflict rule (rewrite over append).
            existing = entries[seen[path]]
            if existing['intent'] == INTENT_APPEND and intent == INTENT_REWRITE:
                existing['intent'] = INTENT_REWRITE
            continue
        seen[path] = len(entries)
        entries.append({'path': path, 'intent': intent})
    done_when = data.get('done_when')
    if not isinstance(done_when, str) or not done_when.strip():
        return None, 'missing_done_when'
    if done_when.splitlines() != [done_when]:
        return None, 'invalid_done_when'
    skills = data.get('skills', [])
    if not isinstance(skills, list) or any(not isinstance(s, str) or not s.strip() for s in skills):
        return None, 'invalid_skills'
    # A line separator in a skills entry is the same injection surface ``title``
    # and ``done_when`` are guarded against: the entry is interpolated into an
    # item line, so a newline would open a second list block or a new heading.
    if any(skill.splitlines() != [skill] for skill in skills):
        return None, 'invalid_skills'
    persona = data.get('persona')
    if persona is not None and (not isinstance(persona, str) or not persona.strip()):
        return None, 'invalid_persona'
    if isinstance(persona, str) and persona.splitlines() != [persona]:
        return None, 'invalid_persona'
    return (
        {
            'title': title.strip(),
            'surface': entries,
            'done_when': done_when.strip(),
            'skills': [skill.strip() for skill in skills],
            'persona': persona.strip() if isinstance(persona, str) else None,
        },
        '',
    )


def _done_when_span(lines: list[str], masked: list[bool]) -> tuple[int, int] | None:
    """Locate the Done-when block as ``[start, end)``, or ``None`` when absent.

    A label opens a paragraph that runs to the next blank line or heading; a
    heading opens a body that runs to the next heading. Masked lines — fenced or
    indented code — are skipped.
    """
    for index, line in enumerate(lines):
        if masked[index]:
            continue
        if _APPEND_DONE_WHEN_HEADING_RE.match(line):
            end = index + 1
            while end < len(lines) and (masked[end] or not _HEADING_RE.match(lines[end])):
                end += 1
            return (index + 1, end)
        if _APPEND_DONE_WHEN_LABEL_RE.match(line):
            end = index + 1
            while end < len(lines):
                if masked[end]:
                    end += 1
                    continue
                if not lines[end].strip() or _HEADING_RE.match(lines[end]):
                    break
                end += 1
            return (index, end)
    return None


def _is_bare_done_when_label(line: str) -> bool:
    """Whether ``line`` is a Done-when label carrying no clause of its own.

    ``**Done when:**`` is bare; ``**Done when:** the first clause holds.`` is
    not. A clause may never be joined onto a bare label, which is how the
    template shape (label, blank line, bullets) used to corrupt the label.
    """
    match = _APPEND_DONE_WHEN_LABEL_RE.match(line)
    if match is None:
        return False
    return not line[match.end() :].strip('*_ \t:')


def _bullet_block_opener(lines: list[str], masked: list[bool], start: int, bound: int) -> int | None:
    """Index of the first non-blank, unmasked line at or after ``start``, or ``None``."""
    index = start
    while index < bound and not lines[index].strip():
        index += 1
    if index >= bound or masked[index] or _HEADING_RE.match(lines[index]):
        return None
    return index


def _bulleted_done_when_insert(lines: list[str], masked: list[bool], start: int, bound: int) -> tuple[int, str] | None:
    """Locate a bulleted Done-when block, returning ``(insert_at, opener_indent)``.

    The block opens at the first non-blank, unmasked line at or after
    ``start``: when that line is a bullet, the block is bulleted and the
    insertion point is one past its last bullet — including nested bullets,
    indented continuation lines and lazy unindented continuation lines of
    that bullet. ``opener_indent`` is the opening list item's own
    indentation, so a nested bullet's deeper indent never demotes the new
    clause into that nested item. Any other opening — prose, a heading,
    masked (fenced) content, or nothing — means the block is not bulleted and
    ``None`` is returned. A heading (at any allowed indentation), an
    interrupting block (thematic break or blockquote) or a top-level masked
    line ends the walk, so content in a later section is never swallowed as a
    continuation. Masked content indented under the list item (a fenced or
    indented code block owned by the last bullet) is traversed as that item's
    content and left byte-identical, so the new bullet is inserted after it.
    """
    index = _bullet_block_opener(lines, masked, start, bound)
    if index is None or not _ANY_BULLET_RE.match(lines[index]):
        return None
    opener_line = lines[index]
    opener_indent = opener_line[: len(opener_line) - len(opener_line.lstrip(' \t'))]
    last = index
    probe = index + 1
    while probe < bound:
        if masked[probe]:
            if lines[probe][:1] not in (' ', '\t'):
                break
            end = probe
            while end < bound and masked[end]:
                end += 1
            last = end - 1
            probe = end
            continue
        line = lines[probe]
        if _HEADING_RE.match(line) or _THEMATIC_BREAK_RE.match(line) or _BLOCKQUOTE_RE.match(line):
            break
        if line.strip():
            # A bullet, a nested bullet, an indented continuation or a lazy
            # unindented continuation all belong to the block up to here.
            last = probe
        else:
            nxt = probe + 1
            while nxt < bound and not lines[nxt].strip() and not masked[nxt]:
                nxt += 1
            if nxt < bound and not _HEADING_RE.match(lines[nxt]):
                nxt_line = lines[nxt]
                if masked[nxt]:
                    if nxt_line[:1] in (' ', '\t'):
                        probe = nxt
                        continue
                elif _ANY_BULLET_RE.match(nxt_line) or nxt_line[:1] in (' ', '\t'):
                    probe = nxt
                    continue
            break
        probe += 1
    return last + 1, opener_indent


def _prose_paragraph_after(lines: list[str], masked: list[bool], start: int) -> int | None:
    """Last line of the prose paragraph opening at the first non-blank after ``start``.

    Blank lines between the label and the paragraph are crossed — that is
    the template's bare-label shape — but a heading, masked content or the
    end of the spec ends the search with ``None``.
    """
    index = start
    while index < len(lines) and not lines[index].strip():
        index += 1
    if index >= len(lines) or masked[index] or _HEADING_RE.match(lines[index]):
        return None
    last = index
    probe = index + 1
    while probe < len(lines) and lines[probe].strip() and not masked[probe] and not _HEADING_RE.match(lines[probe]):
        last = probe
        probe += 1
    return last


def _joined_done_when(current: str, clause: str) -> str:
    """Join ``clause`` onto a prose line with ``; ``, as the append has always done."""
    text = current.rstrip()
    if text.endswith('.'):
        text = text[:-1]
    separator = ' ' if text.endswith(';') else '; '
    return f'{text}{separator}{clause}'


def _last_item_block_end(lines: list[str], start: int, end: int, last_item: int) -> int:
    """The index one past the LAST numbered item's full block.

    The block includes indented child content, including a child block that is
    separated from the item by blank lines (a CommonMark list item may carry a
    blank line before its nested content). It ends at the next non-indented line
    or at the section end.
    """
    index = last_item + 1
    while index < end:
        line = lines[index]
        if not line.strip():
            probe = index + 1
            while probe < end and not lines[probe].strip():
                probe += 1
            if probe < end and lines[probe][:1] in (' ', '\t'):
                index = probe
                continue
            break
        if line[:1] in (' ', '\t'):
            index += 1
            continue
        break
    return index


def _apply_edits(
    lines: list[str], edits: list[tuple[int, list[str]]], replacements: list[tuple[int, str]]
) -> list[str]:
    """Apply in-place replacements and insertions without shifting unconsumed indices.

    Insertions are applied from the highest index down. Two insertions at the
    SAME index are applied in reverse declaration order, so the block declared
    first ends up first in the result.
    """
    result = list(lines)
    for index, text in replacements:
        result[index] = text
    ordered = sorted(enumerate(edits), key=lambda pair: (pair[1][0], pair[0]), reverse=True)
    for _, (index, block) in ordered:
        result[index:index] = block
    return result


def cmd_corpus_append_deliverable(args: argparse.Namespace) -> dict[str, Any]:
    """Append one deliverable, read from a staged file, to a staged spec.

    Numbers the item, unions its declared surface paths into
    ``## Expected Surface``, appends its Done-when clause, and writes the spec in
    one atomic replace. Every refusal is checked BEFORE anything is written and
    carries a distinct code: an unsafe slug (``invalid_slug``), an absent or
    unreadable ledger (``file_not_found`` / ``legacy_layout`` /
    ``ledger_unreadable``), a malformed staged file (``invalid_deliverable_file``),
    an archived spec (``spec_archived``), an absent or ambiguous spec
    (``spec_not_found`` / ``ambiguous_spec``), a malformed ``--plan`` or a spec
    escaping the corpus (``invalid_plan`` / ``spec_escapes_corpus``), a spec with
    no queue row (``row_absent``), a ``launched``/``running`` row
    (``row_in_flight``), a terminal row (``row_terminal``), any other
    non-``staged`` row (``row_not_staged``), an absent or unreadable Deliverables
    section (``deliverables_absent`` / ``deliverables_unreadable``), and an
    absent or unreadable Expected Surface section (``surface_absent`` /
    ``surface_unreadable``).

    Reports the new ``deliverable_count``, the surface entries ADDED (paths not
    already claimed or excluded) and the plan's shared-file figure against
    in-flight work, computed by the same ``corpus cross-check`` read the gate
    uses.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    ledger = _read_ledger(args.slug, allow_archived=False)
    refusal = _ledger_refusal(args.slug, ledger)
    if refusal is not None:
        return refusal
    root = _epic_root(args.slug)
    payload, reason = _load_deliverable_payload(Path(args.file))
    if payload is None:
        return _error(args.slug, 'invalid_deliverable_file', f'the staged deliverable file is not usable: {reason}')
    repo_root = Path(cwd_checkout_root())
    unresolvable = [
        entry['path'] for entry in payload['surface'] if not resolves_as_surface_entry(entry['path'], repo_root)
    ]
    if unresolvable:
        return _error(
            args.slug,
            'invalid_deliverable_file',
            'the surface path(s) the spec reader cannot resolve: ' + _OVERLAP_JOIN.join(unresolvable),
        )
    spec, spec_error = _resolve_corpus_spec(args.slug, args.plan)
    if spec is None:
        # Distinguish an archived spec from an absent one: the archive is where a
        # terminal plan's spec was relocated, so the refusal names the fact.
        archived, _ = _archived_specs(root)
        if any(_spec_matches_row(path, args.plan) for path in archived):
            return _error(args.slug, 'spec_archived', f'plan {args.plan!r} is archived; a live staged spec is required')
        if spec_error is None:
            return _error(args.slug, 'spec_not_found', f'plan {args.plan!r} has no staged spec')
        return spec_error
    plan_id = plan_id_of(spec.name)
    rows = _ordered_plans(ledger.document)
    row = next((candidate for candidate in rows if str(candidate.get('id', '')) == plan_id), None)
    if row is None:
        return _error(args.slug, 'row_absent', f'plan {plan_id!r} has no queue row')
    status = str(row.get('status', ''))
    if status in IN_FLIGHT_PLAN_STATUSES:
        return _error(
            args.slug, 'row_in_flight', f'plan {plan_id!r} is {status}; only a staged spec may be appended to'
        )
    if status in TERMINAL_PLAN_STATUSES:
        return _error(args.slug, 'row_terminal', f'plan {plan_id!r} is {status}; only a staged spec may be appended to')
    if status != 'staged':
        return _error(
            args.slug, 'row_not_staged', f'plan {plan_id!r} is {status}; only a staged spec may be appended to'
        )

    with held_guard(root / QUEUE_GUARD_FILE):
        return _append_deliverable_locked(args, plan_id, spec, payload, repo_root, root)


def _append_deliverable_locked(
    args: argparse.Namespace,
    plan_id: str,
    spec: Path,
    payload: dict[str, Any],
    repo_root: Path,
    root: Path,
) -> dict[str, Any]:
    """Apply the append while holding the queue guard.

    The read-through-publish span runs under the SAME ``queue.lock``
    ``queue --transition`` and a sibling append take, and the row's status is
    re-read INSIDE the guard — so a transition or a second append that raced the
    handler's first read is either serialized before this span or makes it
    refuse, never silently overwritten.
    """
    current_row, _ = read_row_file(row_path(root, plan_id))
    current_status = str(current_row.get('status', '')) if current_row is not None else ''
    if current_status != 'staged':
        if current_status in IN_FLIGHT_PLAN_STATUSES:
            return _error(
                args.slug,
                'row_in_flight',
                f'plan {plan_id!r} is {current_status}; only a staged spec may be appended to',
            )
        if current_status in TERMINAL_PLAN_STATUSES:
            return _error(
                args.slug,
                'row_terminal',
                f'plan {plan_id!r} is {current_status}; only a staged spec may be appended to',
            )
        return _error(
            args.slug, 'row_not_staged', f'plan {plan_id!r} is {current_status}; only a staged spec may be appended to'
        )

    text, read_error = _read_spec(spec)
    if text is None:
        return _error(args.slug, 'surface_unreadable', f'the spec could not be read: {read_error}')
    lines = text.splitlines()
    masked = content_mask(lines)
    facts = read_spec_facts(spec)
    if facts.deliverable_status == DELIVERABLE_ABSENT:
        return _error(args.slug, 'deliverables_absent', 'the spec carries no ## Deliverables section')
    if facts.deliverable_status == DELIVERABLE_UNREADABLE:
        return _error(args.slug, 'deliverables_unreadable', 'the ## Deliverables section holds no numbered item')
    if facts.deliverable_status not in (DELIVERABLE_PARSED, DELIVERABLE_EMPTY):
        return _error(args.slug, 'deliverables_unreadable', 'the ## Deliverables section cannot be counted')
    surface_start, surface_end = _section_span(lines, EXPECTED_SURFACE_HEADING_RE, masked)
    if surface_start < 0:
        return _error(args.slug, 'surface_absent', 'the spec carries no ## Expected Surface section')
    try:
        claim = classify_spec(spec, repo_root)
    except UnclassifiableSpecError:
        return _error(args.slug, 'surface_unreadable', 'the ## Expected Surface section could not be read')
    known = {entry.path for entry in (*claim.claimed, *claim.excluded)} | set(claim.unresolved)
    added = [entry for entry in payload['surface'] if entry['path'] not in known]
    duplicate = [entry['path'] for entry in payload['surface'] if entry['path'] in known]
    append_declared = {entry.path for entry in (*claim.claimed, *claim.excluded) if entry.intent == INTENT_APPEND}
    upgraded: list[str] = []
    upgrade_replacements: list[tuple[int, str]] = []
    for entry in payload['surface']:
        if entry['intent'] != INTENT_REWRITE or entry['path'] not in append_declared:
            continue
        for index, line in enumerate(lines):
            if masked[index]:
                continue
            if f'`{entry["path"]}`' in line and APPEND_MARKER in line:
                upgrade_replacements.append((index, line.replace(APPEND_MARKER, '').rstrip()))
                upgraded.append(entry['path'])
                break

    new_number = facts.deliverable_count + 1
    item_lines = [f'{new_number}. {payload["title"]}']
    if payload['skills']:
        item_lines.append(f'{_DELIVERABLE_CHILD}- Skills: {", ".join(payload["skills"])}')
    if payload['persona']:
        item_lines.append(f'{_DELIVERABLE_CHILD}- Persona: {payload["persona"]}')

    deliverable_start, deliverable_end = _section_span(lines, DELIVERABLES_HEADING_RE, masked)
    item_indices = numbered_item_indices(lines, deliverable_start, deliverable_end, masked)
    if item_indices is None:
        return _error(args.slug, 'deliverables_unreadable', 'the numbered list restarts at a lower indent')
    if item_indices:
        insert_at = _last_item_block_end(lines, deliverable_start, deliverable_end, item_indices[-1])
    else:
        # An EMPTY section has no item to anchor after; the first item goes at
        # the first non-blank body position, and its Done-when follows it.
        insert_at = deliverable_start
        while insert_at < deliverable_end and not lines[insert_at].strip():
            insert_at += 1
    # A blank line separates the new item from whatever follows it when that
    # following line is not already blank.
    trailing_blank = not (insert_at < len(lines) and lines[insert_at].strip())
    done_span = _done_when_span(lines, masked)
    item_block = list(item_lines)
    if done_span is None:
        # No Done-when block exists: the new item carries one, separated from the
        # item by a blank and from whatever follows by a blank.
        item_block += ['', f'Done when: {payload["done_when"]}']
    if not trailing_blank:
        item_block.append('')

    edits: list[tuple[int, list[str]]] = [(insert_at, item_block)]
    replacements: list[tuple[int, str]] = list(upgrade_replacements)

    if added:
        bullet_lines = [
            f'- OBSERVED: `{entry["path"]}`' + (' [append]' if entry['intent'] == INTENT_APPEND else '')
            for entry in added
        ]
        surface_insert = surface_end
        while surface_insert > surface_start and not lines[surface_insert - 1].strip():
            surface_insert -= 1
        # A blank line before the bullets keeps them a list when the section's
        # last content line was prose (not an existing bullet of any marker); a
        # trailing blank keeps the next heading separated when the section had no
        # trailing blank of its own.
        previous_is_prose = (
            surface_insert > surface_start
            and lines[surface_insert - 1].strip()
            and not _ANY_BULLET_RE.match(lines[surface_insert - 1])
        )
        prefix = [''] if previous_is_prose else []
        suffix = [''] if surface_insert == surface_end else []
        edits.append((surface_insert, [*prefix, *bullet_lines, *suffix]))

    if done_span is not None:
        done_start, done_end = done_span
        clause = payload['done_when']
        # A heading-form block that ends at end-of-file has an empty span
        # (``done_start == len(lines)``): no opener line exists to classify,
        # and the anchor-less fallback below inserts the clause.
        opener_line = lines[done_start] if done_start < len(lines) else ''
        is_label_form = bool(_APPEND_DONE_WHEN_LABEL_RE.match(opener_line))
        # A bulleted block gains a bullet after its last bullet, whatever
        # the label's own line carries. For a label form the span stops at
        # the blank line the template puts after the label, so the bullet
        # search crosses blank lines from just after the label; for a
        # heading form the span already runs to the next heading. Masked
        # (fenced) content is never read as bullets.
        bullet_search = (done_start + 1, len(lines)) if is_label_form else (done_start, done_end)
        bullet_insert = _bulleted_done_when_insert(lines, masked, *bullet_search)
        if bullet_insert is not None:
            insert_at, indent = bullet_insert
            edits.append((insert_at, [f'{indent}- {clause}']))
        elif is_label_form and _is_bare_done_when_label(lines[done_start]):
            # A bare label is never joined onto, even when what follows it
            # is a prose paragraph rather than bullets: the clause joins
            # that paragraph's last line, or becomes the block's first
            # bullet when nothing followable stands after the label.
            prose_anchor = _prose_paragraph_after(lines, masked, done_start + 1)
            if prose_anchor is not None and not _ANY_BULLET_RE.match(lines[prose_anchor]):
                replacements.append((prose_anchor, _joined_done_when(lines[prose_anchor], clause)))
            elif prose_anchor is not None:
                edits.append((prose_anchor + 1, [f'- {clause}']))
            else:
                edits.append((done_start + 1, [f'- {clause}']))
        else:
            anchor = None
            for index in range(done_end - 1, done_start - 1, -1):
                if lines[index].strip() and not masked[index]:
                    anchor = index
                    break
            if anchor is not None:
                replacements.append((anchor, _joined_done_when(lines[anchor], clause)))
            else:
                edits.append((done_start, [f'Done when: {clause}', '']))

    new_lines = _apply_edits(lines, edits, replacements)
    new_text = '\n'.join(new_lines) + ('\n' if text.endswith('\n') else '')
    atomic_write_file(spec, new_text)

    updated = read_spec_facts(spec)
    shared_count: Any = 'unknown'
    prompt_required: Any = 'unknown'
    comparison_determinate: Any = 'unknown'
    comparison_reason: str = ''
    shared_files: list[str] = []
    try:
        cross_check = cmd_corpus_cross_check(argparse.Namespace(slug=args.slug))
    except Exception as error:
        cross_check = {'status': 'error', 'error': 'cross_check_failed', 'message': str(error)}
    if cross_check.get('status') == 'success':
        comparison = next(
            (row for row in cross_check.get('spec_comparisons', []) if row.get('spec') == spec.name), None
        )
        if comparison is not None:
            shared_count = comparison.get('max_shared_file_count', 0)
            prompt_required = comparison.get('overlap_prompt_required', False)
            comparison_determinate = comparison.get('comparison_determinate', True)
            comparison_reason = str(comparison.get('reason', ''))
            shared_files = [
                row.get('overlapping_files', '')
                for row in cross_check.get('gate_overlap_matches', [])
                if row.get('spec') == spec.name
            ]
    return {
        'status': 'success',
        'operation': 'corpus-append-deliverable',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'plan_id': plan_id,
        'spec': spec.name,
        'deliverable_count': updated.deliverable_count,
        'deliverable_status': updated.deliverable_status,
        'items_added': 1,
        'entries_added_count': len(added),
        'entries_added': [entry['path'] for entry in added],
        'entries_already_declared_count': len(duplicate),
        'entries_already_declared': duplicate,
        'entries_upgraded_count': len(upgraded),
        'entries_upgraded': upgraded,
        'max_shared_file_count': shared_count,
        'overlap_prompt_required': prompt_required,
        'comparison_determinate': comparison_determinate,
        'comparison_reason': comparison_reason,
        'shared_files': shared_files,
    }


def _spec_within_corpus(path: Path, plans_dir: Path) -> bool:
    """Report whether ``path`` resolves to a location under ``plans_dir``.

    ``_spec_paths`` accepts symlinks to regular files and ``_read_spec``
    follows them, so without this check a ``plans/PLAN-01.md`` symlink could
    win selection and return an arbitrary readable file in the read body
    (CWE-22). ``False`` when the link escapes the corpus or cannot be resolved
    at all.
    """
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError):
        return False
    try:
        resolved.relative_to(plans_dir)
    except ValueError:
        return False
    return True


def _resolve_corpus_spec(slug: str, plan: str) -> tuple[Path | None, dict[str, Any] | None]:
    """Resolve one plan id to its staged spec file, or the refusal naming why not.

    The ONE resolution seam every corpus verb that addresses a single spec uses —
    ``corpus read`` and ``corpus spec-skills`` — so the two cannot disagree about
    which file a plan id names. ``--plan`` is validated against the anchored
    settled plan-id grammar before any match; an exact stem match wins outright, a
    single prefix match resolves, zero matches return ``spec_not_found`` carrying
    ``available_specs``, several prefix matches return ``ambiguous_spec`` carrying
    ``candidates``, and a match resolving outside ``plans/`` (symlink escape)
    returns ``spec_escapes_corpus``. Returns ``(spec, None)`` on success and
    ``(None, error_envelope)`` otherwise.
    """
    if not _ADD_ROW_PLAN_ID_RE.match(plan):
        return None, _error(slug, 'invalid_plan', f'--plan must be a plan id ({PLAN_ID_SEGMENT}), got: {plan!r}')
    root = _epic_root(slug, allow_archived=True)
    if not root.is_dir():
        return None, _error(slug, 'not_found', f'epic {slug!r} has no store tree')
    specs = _spec_paths(root)
    try:
        plans_dir = (root / PLANS_SUBDIR).resolve()
    except (OSError, RuntimeError):
        return None, _error(slug, 'not_found', f'epic {slug!r} has no resolvable plans tree')
    candidates: list[Path] = []
    for path in specs:
        if not _spec_matches_row(path, plan):
            continue
        if not _spec_within_corpus(path, plans_dir):
            try:
                path.resolve()
            except (OSError, RuntimeError):
                return None, _error(slug, 'unreadable', f'spec {path.name!r} could not be read', spec=path.name)
            return None, _error(
                slug,
                'spec_escapes_corpus',
                f'spec {path.name!r} resolves outside {PLANS_SUBDIR}/ and is refused',
                spec=path.name,
            )
        candidates.append(path)
    matches = sorted(candidates)
    exact = next((path for path in matches if path.stem == plan), None)
    if exact is not None:
        return exact, None
    if len(matches) == 1:
        return matches[0], None
    if not matches:
        return None, _error(
            slug,
            'spec_not_found',
            f'no spec file for plan {plan!r} in {PLANS_SUBDIR}/',
            available_specs=[path.name for path in specs],
        )
    return None, _error(
        slug,
        'ambiguous_spec',
        f'plan {plan!r} matches several spec files; pass the exact spec stem',
        candidates=[path.name for path in matches],
    )


def cmd_corpus_read(args: argparse.Namespace) -> dict[str, Any]:
    """Return one staged spec's body through the sanctioned read path.

    The script-mediated alternative to a direct ``Read`` of
    ``.plan/orchestrator/{slug}/plans/PLAN-NN-*.md`` — the use case the
    ``.plan/`` scripts-only rule did not cover, forcing five independent
    direct-read violations before this verb existed. Read-only: resolves
    through the same tracked-config-tier store resolver every per-epic path
    uses (cwd-relative — a worktree reads its own branch's copy, not main's),
    reads the single matching spec file, and writes nothing.

    The match is :func:`_resolve_corpus_spec`'s — the same resolution
    ``corpus spec-skills`` uses. An unreadable file returns ``unreadable``; an
    unsafe slug returns ``invalid_slug``; a slug with no store tree returns
    ``not_found``. An absent spec is never rendered as an empty body.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    plan = args.plan
    spec, refusal = _resolve_corpus_spec(args.slug, plan)
    if refusal is not None:
        return refusal
    assert spec is not None
    text, error = _read_spec(spec)
    if text is None:
        return _error(args.slug, error, f'spec {spec.name!r} could not be read', spec=spec.name)
    lines = text.splitlines()
    return {
        'status': 'success',
        'operation': 'corpus-read',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'plan': plan,
        'spec': spec.name,
        'size_bytes': len(text.encode('utf-8')),
        'line_count': len(lines),
        'body': text,
    }


# --- the spec-skills suggestion verb -----------------------------------------
#
# ``corpus spec-skills`` is the orchestrator side of the per-deliverable
# ``Skills:`` / ``Persona:`` declaration the plan-spec template asks for. It reads
# the declaration through the SAME shared reader the runbook lane uses, maps the
# spec's declared surface to modules through the project's architecture, and
# reports the domain skills the PROJECT CONFIGURES for those paths.
#
# The SKILL SOURCE is the project's configured skill domains, read through
# ``manage-config skill-domains get`` — the configuration's own read verb, which
# merges the owning bundle's extension profiles with the operator's inclusion and
# veto configuration. The configured profile blocks and ``file_globs`` are served
# by that verb; the profiles themselves live in the bundle's extension, so this
# verb never re-derives them. The module record carries a ``skills_by_profile`` map
# too, but it is a PERSISTED enrichment that can be stale (this repository's own
# ``pm-dev-python`` record carries another domain's skills), so the configuration
# is the source that cannot disagree with what the project declares.
#
# The suggestion is the domain's ``core`` and ``implementation`` defaults, with the
# project's ``excluded_skills`` veto APPLIED through the one shared filter every
# other seam uses — an exclusion wins whichever producer surfaced the skill.
#
# WHICH domain applies is decided in two rungs, most specific first: the path's
# own file type against each domain's configured ``file_globs`` (the project's
# domain-detection knowledge, so a ``.py`` path gets the python domain's skills
# even inside a plugin bundle), and failing that the domains the architecture
# reports as applicable to the module owning the path. A path neither rung places
# is reported ``unmapped`` and its skills are never guessed.

#: The persona each path KIND suggests, from the template's closed set. The set
#: itself is authored once in `templates/plan-spec.md` and pinned by the template
#: test; this map names only the three kinds a path can take.
SPEC_SKILLS_PERSONA_BY_KIND = {'source': 'implementer', 'test': 'module-tester', 'document': 'documenter'}
#: The kind order a mixed surface resolves its ONE suggested persona in.
SPEC_SKILLS_KIND_ORDER = ('source', 'test', 'document')

#: Suffixes that make a path a DOCUMENT. Matched case-insensitively.
_DOCUMENT_PATH_SUFFIXES = frozenset({'.adoc', '.md', '.rst', '.txt'})

#: The two clients this verb reads through, addressed the way every script
#: addresses a sibling.
_ARCHITECTURE_NOTATION = 'plan-marshall:manage-architecture:architecture'
_CONFIG_NOTATION = 'plan-marshall:manage-config:manage-config'


def _executor_path() -> str:
    """The checkout's own executor, absolute when it resolves.

    The sibling verbs are launched from any working directory this process was
    started in, so a cwd-relative ``.plan/execute-script.py`` would turn every read
    into a failure the moment the cwd is not the repository root. The registry's
    own resolver is the one seam that knows where the executor lives; the relative
    form stays the fallback for a checkout it cannot resolve.
    """
    try:
        from plugin_registry import default_executor_path

        resolved = default_executor_path(Path(cwd_checkout_root()))
    except Exception:
        resolved = None
    return str(resolved) if resolved is not None else '.plan/execute-script.py'


def _script_payload(
    notation: str,
    arguments: list[str],
    *,
    project_config: bool = False,
    cwd: Path | None = None,
) -> dict[str, Any] | None:
    """Run one sibling script verb and return its parsed TOON payload.

    ``None`` when the call could not run, exited non-zero, or returned something
    that is not a TOON object — a failed read is reported as one, never guessed at.

    ``project_config`` reads the CHECKOUT's configuration: it drops the
    ``PLAN_BASE_DIR`` override from the child environment, because that variable
    redirects a *store* (a test fixture's, a plan-local one), and the domain
    configuration this verb reports is the one in the checkout's ``.plan/`` —
    never a store's.

    ``cwd`` runs the child in a given directory, which is what lets a caller read
    a FIXTURE checkout's configuration instead of the one the calling process
    happens to sit in. The executor path is resolved by :func:`_executor_path`
    from THIS checkout (that resolver's own relative fallback is documented
    there), and a relative fallback is made absolute against the CHECKOUT root
    before the child is started: resolved inside ``cwd`` it would name nothing in a
    fixture, and resolved against a process cwd that is not the checkout it would
    name the wrong file — so the child dispatches through this checkout's script
    map whatever directory it runs in.
    """
    env = None
    if project_config:
        env = {key: value for key, value in os.environ.items() if key != 'PLAN_BASE_DIR'}
    executor = _executor_path()
    if cwd is not None and not Path(executor).is_absolute():
        executor = str((Path(cwd_checkout_root()) / executor).resolve())
    argv = [sys.executable, executor, notation, *arguments]
    try:
        completed = subprocess.run(argv, capture_output=True, text=True, timeout=120, env=env, cwd=cwd)
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0 or not completed.stdout.strip():
        return None
    try:
        parsed = parse_toon(completed.stdout)
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


def _spec_path_kind(path: str) -> str:
    """Classify one declared path as ``source``, ``test`` or ``document``."""
    lowered = path.casefold()
    name = lowered.rsplit('/', 1)[-1]
    if (
        name.startswith('test_')
        or lowered.startswith(('test/', 'tests/'))
        or '/test/' in lowered
        or '/tests/' in lowered
    ):
        return 'test'
    if Path(name).suffix in _DOCUMENT_PATH_SUFFIXES or lowered.startswith('doc/'):
        return 'document'
    return 'source'


def _profile_default_skills(profiles: Any, profile: str) -> list[str]:
    """The ``{profile}.defaults`` skill list of one configured profile block."""
    block = profiles.get(profile) if isinstance(profiles, dict) else None
    rows = block.get('defaults') if isinstance(block, dict) else None
    if not isinstance(rows, list):
        return []
    skills: list[str] = []
    for row in rows:
        skill = row.get('skill') if isinstance(row, dict) else None
        if isinstance(skill, str) and skill:
            skills.append(skill)
    return skills


def _suggested_skills(domain: dict[str, Any]) -> list[str]:
    """A configured domain's ``core`` + ``implementation`` defaults, after the veto.

    The project's ``excluded_skills`` list removes a skill whichever producer
    surfaced it, so the veto is applied through the ONE shared filter every other
    seam uses (:func:`extension_base.filter_skill_map`) rather than re-implemented
    here. ``core`` comes first because it is always merged into the profiles a
    task loads; a skill both blocks name appears once.
    """
    config = domain['config']
    profiles = {
        key: value
        for key, value in config.items()
        if isinstance(value, dict) and ('defaults' in value or 'optionals' in value)
    }
    flat_defaults = config.get('defaults')
    if not profiles and isinstance(flat_defaults, list):
        # A FLAT-configured domain keeps its defaults at the top level rather than
        # under a profile key; reading only nested blocks would report it as a
        # domain with no skills.
        profiles = {'flat': {'defaults': flat_defaults}}
    raw_exclusions = config.get('excluded_skills')
    exclusions = {str(item) for item in raw_exclusions} if isinstance(raw_exclusions, list) else set()
    bundle = config.get('bundle')
    from extension_base import filter_skill_map

    filtered = filter_skill_map(profiles, exclusions, bundle if isinstance(bundle, str) else '')
    combined: list[str] = []
    for profile in ('core', 'implementation', 'flat'):
        for skill in _profile_default_skills(filtered, profile):
            if skill not in combined:
                combined.append(skill)
    return combined


#: ``skill_domains`` siblings that are bookkeeping rather than domains, so
#: ``skill-domains get`` cannot read them and they are not "unreadable domains".
_CONFIG_BOOKKEEPING_KEYS = frozenset({'active_profiles'})


def _configured_domains() -> tuple[list[dict[str, Any]], bool, list[str]]:
    """Every configured domain with its ``file_globs`` and its profile blocks.

    Returns ``(domains, readable, unreadable_keys)``. ``readable`` is false when the
    DOMAIN KEY list could not be read at all — an unreadable configuration is a
    failed read, never a project that configures no domains. A single key whose
    block cannot be read is named in ``unreadable_keys`` rather than reported as a
    domain with no skills: partial unreadability is published, not hidden.

    The domain keys come from ``skill-domains list``; each key's block comes from
    ``skill-domains get``, whose payload carries ``file_globs`` and one key per
    profile.
    """
    listing = _script_payload(_CONFIG_NOTATION, ['skill-domains', 'list'], project_config=True)
    keys = listing.get('domains') if isinstance(listing, dict) else None
    if not isinstance(keys, list):
        return [], False, []
    domains: list[dict[str, Any]] = []
    unreadable: list[str] = []
    for key in keys:
        if not isinstance(key, str):
            continue
        if key in _CONFIG_BOOKKEEPING_KEYS:
            continue
        payload = _script_payload(_CONFIG_NOTATION, ['skill-domains', 'get', '--domain', key], project_config=True)
        if payload is None or payload.get('status') != 'success':
            unreadable.append(key)
            continue
        globs = payload.get('file_globs')
        domains.append(
            {
                'domain': key,
                'globs': [entry for entry in globs if isinstance(entry, str)] if isinstance(globs, list) else [],
                'config': payload,
            }
        )
    return domains, True, unreadable


def _glob_matches(path: str, glob: str) -> bool:
    """Whether *path* matches one configured domain glob.

    A leading ``**/`` means "any directory", so the remainder also matches the path
    as a whole (``*.py`` matches ``a/b.py``): the project writes its globs for a
    filesystem walker, and a repo-relative path is what this verb holds.
    """
    if fnmatch.fnmatch(path, glob):
        return True
    return glob.startswith('**/') and fnmatch.fnmatch(path, glob[3:])


def _module_for_path(path: str) -> tuple[str, str]:
    """The module owning *path*, and how the lookup went.

    The state is one of ``resolved``, ``truncated``, ``failed`` and ``absent``. A
    ``failed`` read and an ``absent`` ownership are different facts: a subprocess
    that could not run must never be published as "no module owns this path", which
    would tell the author to record ``none`` over a lookup that never happened.
    """
    payload = _script_payload(_ARCHITECTURE_NOTATION, ['which-module', '--path', path])
    if payload is None or payload.get('status') != 'success':
        return '', 'failed'
    module = payload.get('module')
    if not isinstance(module, str) or not module:
        return '', 'truncated' if payload.get('truncated') else 'absent'
    return module, 'resolved'


def _applicable_domains(module: str) -> list[str]:
    """The domain keys the architecture reports as applicable to *module*."""
    payload = _script_payload(_ARCHITECTURE_NOTATION, ['suggest-domains', '--module', module])
    rows = payload.get('domains') if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return []
    keys: list[str] = []
    for row in rows:
        key = row.get('domain') if isinstance(row, dict) else None
        if isinstance(key, str) and key:
            keys.append(key)
    return keys


def _domain_for_path(
    path: str,
    module: str,
    domains: list[dict[str, Any]],
    applicable: dict[str, list[str]],
) -> tuple[dict[str, Any] | None, str]:
    """The configured domain *path* resolves to, with the rung that placed it."""
    chosen: dict[str, Any] | None = None
    best = -1
    for entry in domains:
        for glob in entry['globs']:
            if _glob_matches(path, glob) and len(glob) > best:
                best = len(glob)
                chosen = entry
    if chosen is not None:
        return chosen, 'file_glob'
    if module:
        if module not in applicable:
            applicable[module] = _applicable_domains(module)
        for key in applicable[module]:
            for entry in domains:
                if entry['domain'] == key:
                    return entry, 'module_domain'
    return None, ''


def cmd_corpus_spec_skills(args: argparse.Namespace) -> dict[str, Any]:
    """Report a spec's skills declaration, its suggested fill, and its emit verdict.

    Read-only. Three facts, each with its own source:

    - the DECLARATION, read through the shared ``spec_skills`` reader (the same
      one the runbook lane loads), with every named skill probed for existence;
    - the SUGGESTION, derived from the spec's declared surface paths mapped to
      modules through the architecture client and placed in a configured domain
      by the project's own domain knowledge (see the block above) — a path no rung
      places is reported ``unmapped``, never guessed. The surface is a SPEC-level
      section, so the suggestion is ONE spec-wide list applied to every
      deliverable; ``suggestion_scope: spec`` states that, and a deliverable that
      touches only part of the surface narrows by hand;
    - the EMIT VERDICT, ``emit_allowed``: false exactly when a declared skill does
      not exist, so ``next`` can refuse to emit the spec and name what is missing.

    A spec that declares nothing is legal — ``declaration: none named`` — and still
    emits; the template asks for the lines, it does not make them load-bearing.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    plan = args.plan
    spec, refusal = _resolve_corpus_spec(args.slug, plan)
    if refusal is not None:
        return refusal
    assert spec is not None
    try:
        declaration = spec_skills.resolve_deliverable_skills(spec)
    except ValueError as exc:
        code = str(exc)
        if code == 'spec_unreadable':
            return _error(args.slug, 'unreadable', f'spec {spec.name!r} could not be read', spec=spec.name)
        return _error(args.slug, code, 'a bare skill name has no bundle to resolve in')
    try:
        derivation_status, claim = _surface_state(spec, Path(cwd_checkout_root()))
    except Exception:
        derivation_status, claim = SURFACE_UNREADABLE, None
    surface_unreadable = ''
    if derivation_status == SURFACE_UNREADABLE:
        surface_unreadable = _read_spec(spec)[1] or 'the surface could not be classified'

    domains, domains_readable, domains_unreadable = _configured_domains()
    applicable: dict[str, list[str]] = {}
    path_rows: list[dict[str, Any]] = []
    for entry in claim.claimed if claim is not None else ():
        module, module_state = _module_for_path(entry.path)
        domain, rung = _domain_for_path(entry.path, module, domains, applicable) if domains_readable else (None, '')
        mapped = domain is not None
        reason = ''
        if not mapped:
            if not domains_readable:
                reason = 'unmapped: the project configuration could not be read'
            elif module_state == 'failed':
                reason = 'unmapped: the module lookup failed'
            elif module_state == 'truncated':
                reason = 'unmapped: the module lookup was truncated'
            elif module_state == 'absent':
                reason = 'unmapped: no module owns the path'
            else:
                reason = 'unmapped: no configured domain matches the path'
        path_rows.append(
            {
                'path': entry.path,
                'module': module,
                'domain': domain['domain'] if domain is not None else '',
                'domain_source': rung if domain is not None else '',
                'kind': _spec_path_kind(entry.path),
                'persona': SPEC_SKILLS_PERSONA_BY_KIND[_spec_path_kind(entry.path)],
                'mapped': mapped,
                'reason': reason,
                'skills': _suggested_skills(domain) if domain is not None else [],
            }
        )
    for raw in claim.unresolved if claim is not None else ():
        kind = _spec_path_kind(raw)
        path_rows.append(
            {
                'path': raw,
                'module': '',
                'domain': '',
                'domain_source': '',
                'kind': kind,
                'persona': SPEC_SKILLS_PERSONA_BY_KIND[kind],
                'mapped': False,
                'reason': 'unmapped: not a resolvable repo path',
                'skills': [],
            }
        )
    kinds = {row['kind'] for row in path_rows}
    suggested_persona = next(
        (SPEC_SKILLS_PERSONA_BY_KIND[kind] for kind in SPEC_SKILLS_KIND_ORDER if kind in kinds), ''
    )
    suggested = sorted({skill for row in path_rows for skill in row['skills']})
    deliverables = [
        {
            'number': row['number'],
            'title': row['title'],
            'declared_skills': row.get('declared_skills', []),
            'declared_persona': row['persona'],
            'suggested_persona': suggested_persona,
            'skills': suggested,
        }
        for row in declaration['deliverables']
    ]
    unmapped = [row['path'] for row in path_rows if not row['mapped']]
    return {
        'status': 'success',
        'operation': 'corpus-spec-skills',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'plan': plan,
        'spec': spec.name,
        'skill_source': (
            'skill_domains.{domain}.core+implementation.defaults, excluded_skills applied (project configuration)'
        ),
        'suggestion_scope': 'spec',
        'configured_domains_total': len(domains),
        'configured_domains_readable': domains_readable,
        'configured_domains_unreadable': domains_unreadable,
        'suggestion_unavailable': '' if domains_readable else 'project_configuration_unreadable',
        'declaration': declaration['skills_note'],
        'deliverables_total': len(deliverables),
        'deliverables': deliverables,
        'surface_derivation_status': derivation_status,
        'surface_unreadable_reason': surface_unreadable,
        'surface_paths_total': len(path_rows),
        'paths': path_rows,
        'suggested_skills': suggested,
        'suggested_persona': suggested_persona,
        'unmapped_count': len(unmapped),
        'unmapped': unmapped,
        'missing_skills': declaration['missing_skills'],
        'missing_probed': declaration['missing_probed'],
        'emit_allowed': not declaration['missing_skills'],
    }


def cmd_corpus_verdicts(args: argparse.Namespace) -> dict[str, Any]:
    """Parse every re-grounding verdict bullet across the corpus. Read-only.

    The ONLY interpreter of the verdict line in the tree. One row per claim that
    carries a verdict bullet, with the five parsed keys plus the derived
    ``admits`` boolean and the ``stale`` / ``staleness_basis`` pair. A bullet that
    does not parse is returned with ``verdict: indeterminate``, ``admits: false``
    and the offending line quoted verbatim — never dropped. ``specs_scanned`` and
    ``claims_scanned`` ride the payload so a ``count: 0`` states which zero it is.

    ``stale`` is derived from CONTENT, not from a bare HEAD inequality: the spec's
    declared ``## Expected Surface`` is resolved once per spec through the single
    sanctioned reader, and the two-tree difference between the verdict's anchor
    sha and HEAD is matched against it. The rule is defined once in
    ``persona-plan-orchestrator/standards/orchestration-model.md`` § Re-Grounding
    Verdict Field; :func:`classify_staleness` enacts it. Every row publishes the
    ``staleness_basis`` its value was computed on — a member of
    :data:`STALENESS_BASES`, including the indeterminate rows — so a conservative
    fallback is legible as a fallback rather than as a checked reading, and
    ``staleness_basis_tally`` spans the WHOLE vocabulary with stated zeros beside
    ``stale_count``. Staleness stays REPORTED-ONLY: :func:`_admits` reads neither
    field, so no admission outcome moves with it.

    Rows are addressed at two scopes (see :func:`_spec_verdict_rows`), so ``count``
    and ``blocking_count`` span claim-scoped AND section-scoped rows while
    ``claims_scanned`` continues to count claims only — the two denominators are
    deliberately not the same population.

    Parse coverage rides the payload beside them: ``claim_section_states`` tallies
    every spec over the WHOLE :data:`CLAIM_SECTION_STATES` vocabulary, and
    ``unreadable_claim_sections`` names each spec whose claim section could not be
    read, quoting its ``first_line`` and reporting whether a ``section_verdict`` is
    already ``present`` or still ``absent`` — the second being exactly the set that
    contributes a blocking row. Both are computed over ``specs_scanned``, never
    over ``specs_total``: a spec whose file could not be read at all is counted in
    ``unreadable`` instead and is in no parse state.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    root = _epic_root(args.slug, allow_archived=True)
    if not root.is_dir():
        return _error(args.slug, 'not_found', f'epic {args.slug!r} has no store tree')
    specs = _spec_paths(root)
    repo_root = Path(cwd_checkout_root())
    head = _current_head_sha()
    # Shared across the WHOLE run, keyed by ``checked_at``: one re-grounding pass
    # routinely stamps the whole corpus at one commit, so a per-spec cache would
    # re-issue that single tree diff once per spec.
    diff_cache: dict[str, list[str] | None] = {}
    # Shared across the WHOLE run, keyed by the anchor AS WRITTEN: specs
    # routinely share one re-grounding anchor, so a per-spec cache would
    # re-issue that single resolution once per spec.
    anchor_cache: dict[str, str | None] = {}
    rows: list[dict[str, Any]] = []
    unreadable: list[dict[str, str]] = []
    unreadable_sections: list[dict[str, str]] = []
    state_counts = dict.fromkeys(CLAIM_SECTION_STATES, 0)
    specs_scanned = 0
    claims_scanned = 0
    for spec in specs:
        text, error = _read_spec(spec)
        if text is None:
            unreadable.append({'spec': spec.name, 'error': error})
            continue
        specs_scanned += 1
        lines = text.splitlines()
        section = _parse_claim_section(lines)
        state_counts[section['state']] += 1
        claims_scanned += len(section['claims'])
        context = _spec_staleness_context(spec, repo_root, head, diff_cache, anchor_cache)
        rows.extend(_spec_verdict_rows(spec.name, lines, section, context))
        if section['state'] == CLAIM_SECTION_UNREADABLE:
            unreadable_sections.append(
                {
                    'spec': spec.name,
                    'first_line': section['first_line'],
                    'section_verdict': ('present' if section['section_verdict_line'] >= 0 else 'absent'),
                }
            )
    # Derived from the WHOLE :data:`STALENESS_BASES` vocabulary rather than from
    # the bases the corpus happens to be in, so a basis no row reached publishes a
    # stated zero — the same construction ``claim_section_states`` uses, and the
    # reason the tally's counts always sum to ``count``.
    basis_counts = dict.fromkeys(STALENESS_BASES, 0)
    for row in rows:
        basis_counts[row['staleness_basis']] += 1
    return {
        'status': 'success',
        'operation': 'corpus-verdicts',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'governing_authority': STALENESS_GOVERNING_AUTHORITY,
        'head_sha': head,
        'specs_total': len(specs),
        'specs_scanned': specs_scanned,
        'claims_scanned': claims_scanned,
        'claim_section_states': [{'state': state, 'count': state_counts[state]} for state in CLAIM_SECTION_STATES],
        'unreadable_claim_section_count': len(unreadable_sections),
        'unreadable_claim_sections': unreadable_sections,
        'count': len(rows),
        'blocking_count': sum(1 for row in rows if not row['admits']),
        'stale_count': sum(1 for row in rows if row['stale']),
        'staleness_basis_tally': [
            {'staleness_basis': basis, 'count': basis_counts[basis], 'detail': _STALENESS_BASIS_DETAIL[basis]}
            for basis in STALENESS_BASES
        ],
        'claims': rows,
        'unreadable_count': len(unreadable),
        'unreadable': unreadable,
    }


def _epic_store_roots() -> tuple[tuple[str, Path], ...]:
    """Resolve the two epic store roots, each paired with its scope name.

    The single place this module derives the store ROOTS. Both are taken as the
    PARENT of an entry resolved through the existing store resolvers
    (:func:`_epic_root` and :func:`file_ops.get_archived_orchestrator_dir`), so a
    root resolves for exactly the same reason every per-epic path does — the walk
    inherits whatever tier those resolvers place the store on — and no
    path-resolution rule is restated here. Both consumers share it: the sibling
    walk below and the ``corpus epics`` enumeration.
    """
    return (
        (SCOPE_ACTIVE, _epic_root(_ROOT_PROBE_ENTRY).parent),
        (SCOPE_ARCHIVED, get_archived_orchestrator_dir(_ROOT_PROBE_ENTRY).parent),
    )


def _scan_epic_store_root(scope: str, root: Path) -> dict[str, Any]:
    """Walk ONE epic store root, reporting what it holds AND what it could not read.

    Returns the root's own row (``root``) plus the three populations its entries
    partition into: ``slugs`` (a directory entry — one epic each),
    ``non_directory`` (an entry that is present but is not an epic tree), and
    ``unreadable`` (an entry whose type could not be determined). Every entry
    ``iterdir`` yields lands in exactly one of the three, so the row's
    ``entries_scanned`` is their sum and a consumer can check that identity
    rather than take the partition on trust. Nothing is silently dropped.

    The row distinguishes the two ways a root yields no slugs, because they mean
    opposite things. ``exists: false`` with an empty ``error`` is a DERIVED zero
    — the store has simply never been scaffolded in this checkout. A non-empty
    ``error`` means the root is THERE but could not be listed (permissions, not a
    directory, I/O), and ``listed`` stays false so an unreadable store is never
    published as an empty one. ``exists`` is false ONLY when the listing failed
    with :class:`FileNotFoundError`; any other failure reports ``exists: true``,
    because something occupies the path.
    """
    row: dict[str, Any] = {
        'scope': scope,
        'path': str(root),
        'exists': False,
        'listed': False,
        'entries_scanned': 0,
        'error': '',
    }
    slugs: list[str] = []
    non_directory: list[dict[str, str]] = []
    unreadable: list[dict[str, str]] = []
    result: dict[str, Any] = {
        'root': row,
        'slugs': slugs,
        'non_directory': non_directory,
        'unreadable': unreadable,
    }
    try:
        entries = sorted(root.iterdir())
    except FileNotFoundError:
        return result
    except OSError as exc:
        row['exists'] = True
        row['error'] = str(exc)
        return result
    row['exists'] = True
    row['listed'] = True
    row['entries_scanned'] = len(entries)
    for entry in entries:
        try:
            is_dir = entry.is_dir()
        except OSError as exc:
            unreadable.append({'scope': scope, 'entry': entry.name, 'error': str(exc)})
            continue
        if is_dir:
            slugs.append(entry.name)
        else:
            non_directory.append({'scope': scope, 'entry': entry.name})
    return result


def cmd_corpus_epics(args: argparse.Namespace) -> dict[str, Any]:
    """Enumerate every epic slug in the store, partitioned into active and archived.

    The DERIVED substrate for any question whose subject is the WHOLE epic
    corpus: a consumer that needs the epic population reads it from here instead
    of hand-assembling or sampling one. Read-only, and slug-free by construction
    — it walks the store roots themselves rather than one epic's tree, so it is
    the only verb in the group that takes no ``--slug``.

    Every count carries the population it was derived from. The roots walked are
    published beside the slug lists, so a zero is a DERIVED zero naming the
    directory that was walked rather than a bare absence; ``entries_scanned``
    states how much was looked at; and every entry the walk saw is accounted for
    as an epic, a non-directory entry, or an unreadable one.

    A slug present in BOTH homes (a partially relocated epic) appears in both
    partitions: ``total_count`` is the row population and ``distinct_count`` the
    union, so the two together state whether such an overlap exists rather than
    hiding it inside one number.
    """
    del args  # slug-free: the whole store is the subject, so there is nothing to address
    roots: list[dict[str, Any]] = []
    by_scope: dict[str, list[str]] = {}
    non_directory: list[dict[str, str]] = []
    unreadable: list[dict[str, str]] = []
    for scope, root in _epic_store_roots():
        scan = _scan_epic_store_root(scope, root)
        roots.append(scan['root'])
        by_scope[scope] = scan['slugs']
        non_directory.extend(scan['non_directory'])
        unreadable.extend(scan['unreadable'])
    active = by_scope[SCOPE_ACTIVE]
    archived = by_scope[SCOPE_ARCHIVED]
    return {
        'status': 'success',
        'operation': 'corpus-epics',
        'store': ORCHESTRATOR_STORE,
        'roots': roots,
        'entries_scanned': sum(row['entries_scanned'] for row in roots),
        'active_count': len(active),
        'archived_count': len(archived),
        'total_count': len(active) + len(archived),
        'distinct_count': len(set(active) | set(archived)),
        'active': active,
        'archived': archived,
        'non_directory_count': len(non_directory),
        'non_directory': non_directory,
        'unreadable_count': len(unreadable),
        'unreadable': unreadable,
    }


def _is_dated_snapshot_of(name: str, owner: str) -> bool:
    """Whether ``name`` is ``owner`` followed by the whole dated-snapshot suffix."""
    return name.startswith(owner) and _DATED_SNAPSHOT_SUFFIX_RE.fullmatch(name[len(owner) :]) is not None


def _is_own_dated_snapshot(name: str, slug: str, epic_names: set[str]) -> bool:
    """Whether ``slug`` is the ONLY epic that ``name`` can be a dated snapshot of.

    One name can read as a dated snapshot of two epics at once — ``a-12-26-09-21``
    is ``a`` plus a date and an ordinal, and equally ``a-12`` plus a date — and
    nothing in the name says which. ``epic_names``, every epic directory name in
    either store root, decides: the name is the queried epic's own only when no
    OTHER existing epic can claim it. A contested name stays a sibling; the cost
    is that a genuine own snapshot carrying a contested name is compared against
    its own epic.
    """
    return _is_dated_snapshot_of(name, slug) and not any(
        _is_dated_snapshot_of(name, other) for other in epic_names if other != slug
    )


def _sibling_epic_roots(slug: str) -> tuple[list[tuple[str, Path]], list[str]]:
    """Enumerate the OTHER epics' store roots, and name what was left out of them.

    Returns ``(roots, excluded_self_snapshots)``: the sibling epic trees in name
    order, each paired with the scope of the store root it was found under
    (:data:`SCOPE_ACTIVE` or :data:`SCOPE_ARCHIVED`), and the sorted directory
    names that were recognised as the queried epic's own dated archive snapshot
    and therefore NOT yielded. The second element is handed back so the caller
    can publish the exclusion; a smaller sibling population that nothing names
    is indistinguishable from a store that simply holds fewer epics.

    The walk yields the SCAN population — every sibling the duplication check
    reads. The scope rides with each root so the launch-gate filter can take the
    archived fact from this walk instead of deriving it a second time from the
    path: an archived sibling is scanned for duplicate work and left out of the
    gate population (see :func:`_gate_outcome`).

    Mirrors the on-query store scan the read verbs document: both
    ``.plan/orchestrator/`` and ``.plan/archived-orchestrators/`` are walked, so
    an archived sibling stays visible to the duplication check. An epic present
    in both homes is yielded once, from the active root, and carries the active
    scope. Two entries are not siblings of the queried epic:

    * the queried epic itself, by exact directory-name equality; and
    * the queried epic's own DATED ARCHIVE SNAPSHOT — an entry of the ARCHIVED
      root named ``{slug}-YY-MM-DD`` or ``{slug}-YY-MM-DD-NN``
      (:func:`_is_own_dated_snapshot`), excluded only while the queried slug has
      a tree in the ACTIVE root. That directory is the same epic under another
      name, so yielding it would compare the epic's corpus against a stale copy
      of itself.

    Both conditions on the second rule are load-bearing. An entry of that name
    in the ACTIVE root is a live epic in its own right and stays a sibling. A
    queried slug with no active tree — an archived epic queried directly — has
    no live corpus for a dated neighbour to duplicate, so nothing is excluded.

    The name-prefix plus date-suffix match is the chosen discriminator because
    the live and the archived ``status.json`` of one epic share no identity
    field: neither carries the slug or an epic id, and ``title`` diverges freely
    between the two. The exclusion therefore depends on the snapshot naming
    convention, which no code enforces, and that dependence is an accepted
    limitation: an unrelated archived epic that happens to carry the dated name
    is excluded, and a snapshot archived under any other name is not. A name
    that another epic present in either root can also claim is never excluded
    (:func:`_is_own_dated_snapshot`).
    """
    roots: dict[str, tuple[str, Path]] = {}
    excluded: set[str] = set()
    store_roots = _epic_store_roots()
    has_active_tree = any((base / slug).is_dir() for scope, base in store_roots if scope == SCOPE_ACTIVE)
    epic_names = {child.name for _, base in store_roots if base.is_dir() for child in base.iterdir() if child.is_dir()}
    for scope, base in store_roots:
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if not child.is_dir() or child.name == slug or child.name in roots:
                continue
            if scope == SCOPE_ARCHIVED and has_active_tree and _is_own_dated_snapshot(child.name, slug, epic_names):
                excluded.add(child.name)
                continue
            roots[child.name] = (scope, child)
    return [roots[name] for name in sorted(roots)], sorted(excluded)


@dataclass(frozen=True)
class _EpicGateFacts:
    """What the launch-gate filter knows about ONE epic, read once per epic.

    ``sibling`` says whether the epic-level reasons apply at all: they do for a
    sibling epic and never for the queried epic's own corpus. ``archived`` is
    the location fact taken from the store walk. ``phase`` is the header phase,
    or ``None`` when the header could not be read as a per-concern header or
    carries no phase. ``queue`` is the epic's row listing, or ``None`` when it
    was not read because the archived location already decides every readable
    spec of the epic.
    """

    sibling: bool
    archived: bool
    phase: str | None
    queue: QueueRead | None


def _epic_gate_facts(root: Path, sibling_scope: str | None) -> _EpicGateFacts:
    """Read the header and the queue of one epic for the launch-gate filter.

    ``root`` is the same epic directory the spec read uses, so the ledger and
    the specs are addressed through one path. ``sibling_scope`` is the scope the
    sibling walk found the epic under, or ``None`` for the queried epic's own
    corpus. An archived sibling reads nothing: its location is decided by the
    walk that found it. The own corpus reads the queue only, because the
    queried epic's own phase and location are not exclusion reasons for its own
    specs.
    """
    sibling = sibling_scope is not None
    if sibling_scope == SCOPE_ARCHIVED:
        return _EpicGateFacts(sibling=True, archived=True, phase=None, queue=None)
    phase: str | None = None
    if sibling:
        state, header, _ = read_header(root)
        value = header.get('phase') if state == LEDGER_OK else None
        phase = value if isinstance(value, str) and value else None
    return _EpicGateFacts(sibling=sibling, archived=False, phase=phase, queue=read_rows(root))


@dataclass(frozen=True)
class _GateOutcome:
    """Where the gate classifier put ONE spec candidate.

    ``excluded`` is the :data:`GATE_EXCLUSION_REASONS` member the spec is left
    out under, or ``None`` when it stays a gate candidate. ``unread`` is the
    :data:`GATE_UNREAD_CAUSES` member naming what could not be read, or ``None``
    when the spec stays in on an established in-flight row. The two are never
    both set: a spec is excluded only when every read behind the reason
    succeeded.
    """

    excluded: str | None = None
    unread: str | None = None


#: The outcome of a candidate that is in flight on established facts — a spec on
#: a ``launched`` or ``running`` row, and every live plan.
_GATE_IN_FLIGHT = _GateOutcome()


@dataclass
class _GateTally:
    """The launch-gate counts of one cross-check call, per candidate kind.

    Seeded over the WHOLE declared vocabularies, so a kind holding no gate
    candidate, a derivation state no gate candidate is in and an exclusion
    reason nothing fell under each publish a stated zero. Every candidate is
    counted exactly once — in ``population`` and ``states`` when it stays a gate
    candidate, in ``excluded`` otherwise — so per kind ``population`` plus the
    sum of ``excluded`` equals the scan population of that kind.

    ``members`` names each gate candidate as ``(kind, name, state, cause)``,
    under the same name the match lists carry for it, so the per-spec
    comparison rows can say WHICH candidate blocks a spec rather than only how
    many do. ``state`` is the candidate's GATE state and ``cause`` the
    :data:`GATE_UNREAD_CAUSES` member behind it, or the empty string.

    The gate state fails closed. A candidate the classifier could not place —
    one carrying an unread cause — may be in flight on a surface nobody
    confirmed, so it is counted as :data:`CANDIDATE_INDETERMINATE` even when
    its own surface is comparable. A candidate that is already non-comparable
    keeps its state, so an unreadable spec file stays ``unreadable``. The scan
    tally is untouched by this: it keeps reporting the surface as derived.
    """

    population: dict[str, int] = field(default_factory=lambda: dict.fromkeys(CANDIDATE_KINDS, 0))
    states: dict[str, dict[str, int]] = field(
        default_factory=lambda: {kind: dict.fromkeys(CANDIDATE_DERIVATION_STATES, 0) for kind in CANDIDATE_KINDS}
    )
    excluded: dict[str, dict[str, int]] = field(
        default_factory=lambda: {kind: dict.fromkeys(GATE_EXCLUSION_REASONS, 0) for kind in CANDIDATE_KINDS}
    )
    members: list[tuple[str, str, str, str]] = field(default_factory=list)

    def count(self, kind: str, name: str, state: str, outcome: _GateOutcome) -> None:
        """Count the candidate ``name`` of ``kind`` in derivation ``state`` under its gate outcome."""
        if outcome.excluded is not None:
            self.excluded[kind][outcome.excluded] += 1
            return
        cause = outcome.unread or ''
        gate_state = CANDIDATE_INDETERMINATE if cause and state == CANDIDATE_COMPARABLE else state
        self.population[kind] += 1
        self.states[kind][gate_state] += 1
        self.members.append((kind, name, gate_state, cause))


def _spec_comparison_rows(
    spec_names: list[str], gate: _GateTally, gate_overlap_matches: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Build the per-spec launch-gate verdict: one row per own spec file.

    ``spec_names`` is every own spec file, an unreadable one included, so the
    row count equals ``specs_total``. A spec's BLOCKING candidates are the gate
    candidates, other than the spec itself, that contributed no comparable
    surface: against those the spec was never compared, so its comparison is
    not determinate. A gate candidate that WAS comparable does not block,
    whether or not it overlaps; overlap is reported separately.

    A gate candidate whose row or epic status could not be read is one of
    them whatever its surface declares: :class:`_GateTally` counts it as
    ``indeterminate``, so it blocks here like any other.

    ``blocking_candidates`` joins ``{candidate_kind}:{name}:{state}`` entries,
    sorted. ``reason`` is derived here from the same entries, naming kind, name
    and state for each — followed, in parentheses, by the
    :data:`GATE_UNREAD_CAUSES` member when the member carries one — and is the
    empty string exactly when
    ``comparison_determinate`` is true. The enforcement site transcribes it and
    composes nothing.

    The overlap columns read ``gate_overlap_matches``, the overlap rows whose
    candidate is a gate candidate. ``gate_overlap_count`` is how many of them
    name the spec, ``max_shared_file_count`` the largest ``overlap_weight``
    among those (0 when there is none), and ``overlap_prompt_required`` whether
    that reaches :data:`OVERLAP_PROMPT_MIN_SHARED_FILES`. The weight is the
    settled intent-aware figure: an unmarked pair weighs its raw shared-file
    count, and only an append/append pairing is reduced (see
    ``epic_spec_parser`` § Entry INTENT).
    """
    rows: list[dict[str, Any]] = []
    for spec in spec_names:
        blocking = sorted(
            member
            for member in gate.members
            if member[2] in CANDIDATE_NON_CONTRIBUTING_STATES and member[:2] != (CANDIDATE_KIND_CORPUS_SPEC, spec)
        )
        shared = [
            row.get('overlap_weight', row['overlap_count']) for row in gate_overlap_matches if row['spec'] == spec
        ]
        max_shared = max(shared, default=0)
        named = ', '.join(
            f'{kind} {name} {state} ({cause})' if cause else f'{kind} {name} {state}'
            for kind, name, state, cause in blocking
        )
        rows.append(
            {
                'spec': spec,
                'comparison_determinate': not blocking,
                'blocking_candidate_count': len(blocking),
                'blocking_candidates': _OVERLAP_JOIN.join(
                    sorted(f'{kind}:{name}:{state}' for kind, name, state, _ in blocking)
                ),
                'reason': f'candidate comparison indeterminate — {named}' if blocking else '',
                'gate_overlap_count': len(shared),
                'max_shared_file_count': max_shared,
                'overlap_prompt_required': max_shared >= OVERLAP_PROMPT_MIN_SHARED_FILES,
            }
        )
    return rows


def _gate_outcome(path: Path, record: dict[str, Any] | None, facts: _EpicGateFacts) -> _GateOutcome:
    """Place the spec at ``path`` in or out of the launch gate, and say on what basis.

    An outcome with ``excluded`` set leaves the spec out under exactly one
    member of :data:`GATE_EXCLUSION_REASONS`. Every other outcome makes the
    spec a GATE CANDIDATE: it can still refuse a plan about to be launched.
    ``record`` is the spec's :func:`_spec_record` result and ``facts`` the
    per-epic read of the epic the spec sits in.

    The classifier fails closed. Whenever it cannot establish a reason the spec
    stays in the gate population rather than being excluded on an assumption,
    and the outcome names what could not be read in ``unread``
    (:data:`GATE_UNREAD_CAUSES`). :class:`_GateTally` counts such a candidate as
    non-comparable whatever its surface declares, so it refuses every own
    candidate:

    1. ``spec_file_unreadable`` — the spec file itself is unreadable
       (``record`` is ``None``). This is decided FIRST and precedes
       ``epic_archived``: an unreadable spec file is treated as in flight
       whatever its row status and whatever its epic's location or phase — on a
       staged, parked or terminal row, in a closed epic and under the archived
       root alike. It applies to sibling specs and to the own corpus.
    2. ``epic_status_unreadable`` — the epic header cannot be read, or carries
       no phase (sibling epics in the active root only).
    3. ``queue_unlistable`` — the epic's queue cannot be listed.
    4. ``row_file_unreadable`` — a row file the spec joins is unreadable.
    5. ``row_not_joined`` / ``row_ambiguous`` — the spec joins no row, or more
       than one row, under :func:`_spec_matches_row`.
    6. ``row_status_unknown`` — the row status is outside
       :data:`VALID_STATUS_VOCABULARY`.

    A spec on a ``launched`` or ``running`` row carries neither field: it is in
    flight on established facts and is counted with its own derivation state.

    For a readable spec the reasons are evaluated in declared order and the
    first match wins. Both epic reasons are decided BEFORE any row is read, so
    a readable spec in an archived or a closed sibling epic is excluded
    whatever its queue row can or cannot be read as:

    * ``epic_archived`` — the epic root came from the archived store root. A
      location fact that needs no file read, so a readable spec under the
      archived root is ``epic_archived`` whatever else in that epic can or
      cannot be read.
    * ``epic_closed`` — an active epic whose header phase is
      :data:`CLOSED_PHASE`.
    * ``row_terminal`` — the row status is in :data:`TERMINAL_PLAN_STATUSES`.
    * ``row_not_in_flight`` — the row status is live and not in
      :data:`IN_FLIGHT_PLAN_STATUSES`, that is staged or parked.

    The two epic reasons apply to sibling specs only. For the queried epic's
    own corpus (``facts.sibling`` false) only the two row reasons are
    evaluated: the queried epic's own phase and location do not exclude its own
    specs, and its header is not consulted.
    """
    if record is None:
        return _GateOutcome(unread=GATE_UNREAD_SPEC_FILE)
    if facts.sibling:
        if facts.archived:
            return _GateOutcome(excluded=GATE_EXCLUDED_EPIC_ARCHIVED)
        if facts.phase is None:
            return _GateOutcome(unread=GATE_UNREAD_EPIC_STATUS)
        if facts.phase == CLOSED_PHASE:
            return _GateOutcome(excluded=GATE_EXCLUDED_EPIC_CLOSED)
    queue = facts.queue
    if queue is None or queue.state == QUEUE_UNLISTABLE:
        return _GateOutcome(unread=GATE_UNREAD_QUEUE)
    readable = [row for row in queue.rows if (row_id := str(row.get('id', ''))) and _spec_matches_row(path, row_id)]
    unreadable = [entry for entry in queue.unreadable_rows if _spec_matches_row(path, Path(entry['file']).stem)]
    if unreadable:
        return _GateOutcome(unread=GATE_UNREAD_ROW_FILE)
    if len(readable) != 1:
        return _GateOutcome(unread=GATE_UNREAD_ROW_AMBIGUOUS if readable else GATE_UNREAD_ROW_MISSING)
    row_status = readable[0].get('status')
    if not isinstance(row_status, str) or row_status not in VALID_STATUS_VOCABULARY:
        return _GateOutcome(unread=GATE_UNREAD_ROW_STATUS)
    if row_status in TERMINAL_PLAN_STATUSES:
        return _GateOutcome(excluded=GATE_EXCLUDED_ROW_TERMINAL)
    if row_status in LIVE_PLAN_STATUSES and row_status not in IN_FLIGHT_PLAN_STATUSES:
        return _GateOutcome(excluded=GATE_EXCLUDED_ROW_NOT_IN_FLIGHT)
    return _GATE_IN_FLIGHT


def _spec_record(epic_slug: str, path: Path, repo_root: Path) -> dict[str, Any] | None:
    """Build one comparable record for a spec file, or ``None`` when unreadable.

    The surface is resolved through :func:`_spec_claim` — the single reader — so
    no consumer can resolve a DIFFERENT surface for the same spec. What each
    consumer then PROJECTS from that one resolution is its own contract, and this
    record's is stated below: it is the comparison population, not the resolved
    set, and the two differ for a spec the gate does not admit.

    ``derivation_status`` rides with the paths so a caller can tell an EMPTY
    comparison from an UNCOMPARABLE one: a spec in any
    :data:`SURFACE_INDETERMINATE_STATES` state contributes no rows to the overlap
    matcher, and without the status its absence from the match list is
    indistinguishable from a checked negative.

    That contract is enforced HERE rather than at each consumer, so the two verbs
    reading this record cannot disagree about one spec. ``classify_spec`` assigns
    :data:`SURFACE_DERIVED` whenever the DERIVED token appears in the section, and
    such a spec may still RESOLVE entries — so a consumer that decided
    comparability from a non-empty ``paths`` set alone would count it comparable
    while ``corpus surfaces`` reported ``admits_disjointness_check: false`` for the
    same spec. Withholding the paths at the source makes ``paths`` mean *"the set
    this spec contributes to the overlap matcher"* rather than *"the set it
    resolves"*, so both verbs derive one answer from one predicate. The resolved
    set is still reachable through ``corpus surfaces``; it is only the
    comparison-population view that is gated.
    """
    text, _ = _read_spec(path)
    if text is None:
        return None
    claim = _spec_claim(path, repo_root)
    status = claim.spec_class if claim is not None else SURFACE_ABSENT
    admits = status not in SURFACE_INDETERMINATE_STATES
    return {
        'name': path.name,
        'pointers': _spec_pointers(text) | {_own_pointer(epic_slug, path.name)},
        'paths': _claimed_paths(claim) if admits else set(),
        'intents': _claimed_intents(claim) if admits else {},
        'derivation_status': status,
    }


def _source_spec_surface(pointers: set[str], repo_root: Path) -> dict[str, str] | None:
    """The declared surface of the ONE spec a live plan was launched from, else ``None``.

    The second surface source of a live plan, consulted only when the plan has
    captured no footprint yet. ``pointers`` is the plan's normalized
    ``source_id`` pointer set. A surface is returned only when that set names
    exactly one spec, the spec file exists inside its epic's ``plans/``
    directory (active tree, else the archived one), it is readable, and
    :func:`_spec_record` reports it ``declarative``. The returned mapping is that
    record's comparison paths with each path's intent, so the plan is compared on
    exactly what its source spec contributes to the overlap matcher.

    Every other case returns ``None`` and the plan stays indeterminate: no
    pointer, more than one pointer, a slug that is not a valid epic slug, a
    path that does not exist or resolves outside ``plans/``, an unreadable
    spec, and a spec in any :data:`SURFACE_INDETERMINATE_STATES` state. A
    surface is never guessed from a spec that did not declare one.
    """
    if len(pointers) != 1:
        return None
    slug, separator, spec_name = next(iter(pointers)).partition(f'/{PLANS_SUBDIR}/')
    if not separator or _validate_slug(slug):
        return None
    root = _epic_root(slug, allow_archived=True)
    path = root / PLANS_SUBDIR / spec_name
    try:
        plans_dir = (root / PLANS_SUBDIR).resolve()
    except (OSError, RuntimeError):
        return None
    if not path.is_file() or not _spec_within_corpus(path, plans_dir):
        return None
    record = _spec_record(slug, path, repo_root)
    if record is None or record['derivation_status'] != SURFACE_DECLARATIVE:
        return None
    return {path: record['intents'].get(path, INTENT_REWRITE) for path in sorted(record['paths'])}


def _live_footprint(plan_dir: Path) -> set[str] | None:
    """Read one live plan's captured footprint, telling "none yet" from "could not read".

    Returns the normalized ``affected_files`` set of the plan's
    ``references.json``, the empty set when the plan has no footprint yet, and
    ``None`` when the footprint could not be read:

    * a non-empty set — ``affected_files`` is a list with at least one string
      entry that normalizes to a non-empty path; other entries are dropped;
    * the empty set — ``references.json`` does not exist, or it is a JSON
      object whose ``affected_files`` key is absent or an empty list;
    * ``None`` — the file exists and cannot be read or decoded, is not valid
      JSON, is not a JSON object, carries an ``affected_files`` that is not a
      list, or carries a non-empty list with no such entry.
    """
    try:
        references = json.loads((plan_dir / 'references.json').read_text(encoding='utf-8'))
    except FileNotFoundError:
        return set()
    except (OSError, ValueError):
        return None
    if not isinstance(references, dict):
        return None
    if 'affected_files' not in references:
        return set()
    affected = references['affected_files']
    if not isinstance(affected, list):
        return None
    paths = {_normalize_path(entry) for entry in affected if isinstance(entry, str) and entry.strip()}
    paths.discard('')
    if affected and not paths:
        return None
    return paths


def _live_plan_records(repo_root: Path) -> tuple[list[dict[str, Any]], int]:
    """Build one comparable record per REAL active plan — the cross-ledger direction.

    Returns ``(records, excluded_sentinel_plan_count)``: the records, and how
    many entries of the active-plan walk were left out because their id names no
    real plan. The count is handed back so the caller can publish the exclusion
    rather than report a smaller live population nothing accounts for.

    A single ledger structurally cannot see a duplicate held in another ledger,
    so the live plan set is enumerated through ``_cmd_sibling_collision``'s own
    active-plan walk and each plan contributes its ``source_id`` origin and a
    comparison surface. The surface has two sources, tried in order, and the
    record names the one that supplied it in ``surface_source``
    (:data:`LIVE_SURFACE_SOURCES`):

    * ``affected_files`` — the plan's captured footprint in ``references.json``
      (:func:`_live_footprint` returned a non-empty set). A plan that has one
      is always compared on it, whatever its source spec declares.
    * ``source_spec`` — for a plan with no footprint yet
      (:func:`_live_footprint` returned the empty set), the declared surface of
      the one spec it was launched from (:func:`_source_spec_surface`).
    * ``none`` — the plan is indeterminate. Either it has no footprint yet and
      its source spec supplied no surface, or its footprint could not be read
      (:func:`_live_footprint` returned ``None``), in which case the source
      spec is not consulted.

    That walk admits every directory carrying a ``status.json``, and the
    plan-less operations sentinel's directory carries one. It is not a plan: it
    has no request, never declares a footprint, and is recreated by the next
    plan-less build if removed — so as a record it would be permanently
    ``comparable: False`` and would alone hold the candidate comparison
    indeterminate. It is skipped through ``marketplace_paths.names_real_plan``,
    the single predicate for "does this id name an actual plan"; this module
    holds no copy of the sentinel value. The skip sits HERE rather than in the
    shared walk for two reasons: the excluded count is local to this consumer,
    and that walk mirrors the plan listing, which still reports the directory —
    narrowing the walk would break the mirror for a consumer the sentinel does
    not affect, since an entry with no traceable source and no surface can
    match neither collision class.

    The skip is keyed on the id and NEVER on an empty path set. A real plan
    with ``surface_source: none`` is still enumerated and flagged
    ``comparable: False`` — the live-side analog of a spec in any
    :data:`SURFACE_INDETERMINATE_STATES` state. It contributes no overlap row
    at all, so without the flag its absence from the match list is
    indistinguishable from a checked negative.

    ``comparable`` is decided by whether a source supplied a surface, not by
    whether that surface is non-empty: a declarative source spec that resolves
    no entry was compared and matched nothing, which is a checked negative.
    """
    records: list[dict[str, Any]] = []
    excluded_sentinel_plan_count = 0
    for plan_id, plan_dir in sorted(_iter_active_plan_dirs().items()):
        if not names_real_plan(plan_id):
            excluded_sentinel_plan_count += 1
            continue
        _, source_id = _read_request_source(plan_dir)
        pointers = _spec_pointers(source_id) if source_id else set()
        footprint = _live_footprint(plan_dir)
        paths = footprint or set()
        intents: dict[str, str] = {}
        surface_source = LIVE_SURFACE_AFFECTED_FILES if paths else LIVE_SURFACE_NONE
        if footprint is not None and not footprint:
            declared = _source_spec_surface(pointers, repo_root)
            if declared is not None:
                paths = set(declared)
                intents = dict(declared)
                surface_source = LIVE_SURFACE_SOURCE_SPEC
        records.append(
            {
                'name': plan_id,
                'pointers': pointers,
                'paths': paths,
                'intents': intents,
                'comparable': surface_source != LIVE_SURFACE_NONE,
                'surface_source': surface_source,
            }
        )
    return records, excluded_sentinel_plan_count


def _glob_stem(container: str) -> str:
    """The stem of a recursive-glob entry, without the trailing ``**``.

    ``test/plan-marshall/**`` stems to ``test/plan-marshall``; the root glob
    ``**`` stems to ``''``. The caller guarantees ``container`` ends with
    ``**`` — the ``recursive_glob`` kind :func:`epic_spec_parser._entry_kind`
    resolves, consulted read-only with no claim-membership change.
    """
    return container[:-2].rstrip('/')


def _contains(container: str, contained: str) -> bool:
    """Whether ``container`` contains ``contained`` under the stated rule.

    Mirror of the shared containment rule hosted in
    ``plan-retrospective/_footprint_resolver.py`` (``declaration_contains``):
    kept as a local mirror because the orchestrator skill cannot import across
    bundle boundaries. The two bodies grade identically by construction — a
    ``recursive_glob`` entry (path ending in ``**``) contains another
    entry's normalized path when that path equals the glob stem or starts
    with ``stem + '/'``. A ``directory`` entry (path ending in ``'/'``)
    contains another entry when that entry equals the directory or starts
    with it. Every other kind — ``file`` and ``filename_glob`` — never
    contains: a ``filename_glob`` with no ``'/'`` never contains across
    directories, and matching without a ``'/'`` boundary (bare
    substring/prefix) never counts.
    """
    if not container or not contained or container == contained:
        return False
    if container.endswith('**'):
        stem = _glob_stem(container)
        if not stem:
            return True
        if contained.endswith('**'):
            other = _glob_stem(contained)
        elif contained.endswith('/'):
            other = contained.rstrip('/')
        else:
            other = contained
        return other == stem or other.startswith(stem + '/')
    if container.endswith('/'):
        if contained.rstrip('/') == container.rstrip('/'):
            return True
        return contained.startswith(container)
    return False


def _covers(left: str, right: str) -> bool:
    """Whether two entries cover each other by exact match or containment.

    Containment runs in BOTH directions: a directory claim covers the files
    beneath it (``_contains(entry, path)``) AND a file beneath a directory covers
    that directory claim (``_contains(path, entry)``) — so ``{'src/'}`` against
    ``{'src/a.py'}`` scores covered in either argument order, matching how the
    shared resolver treats the pair.

    Module-level, and deliberately so: :func:`_currency_compare` and
    :func:`classify_staleness` both decide whether a changed or landed path falls
    inside a declared entry, and two copies of that rule would let a
    ``directory`` or ``recursive_glob`` claim resolve one way for the
    declaration-currency surface and another for the staleness surface.
    """
    return left == right or _contains(left, right) or _contains(right, left)


def _intent_for_path(path: str, intents: dict[str, str]) -> str:
    """The settled intent that covers ``path``, or ``rewrite`` when none does.

    An overlap path can come from a CONTAINMENT match rather than an exact one —
    a directory or recursive-glob claim keys the container, while the overlap row
    names the contained file. The container's intent is the one that governs the
    file, so a containment match is resolved through :func:`_contains` rather
    than defaulting to ``rewrite`` and over-weighting the pair.

    Resolution is MOST-SPECIFIC-FIRST and deterministic: an exact declaration
    wins outright, and among containment matches the LONGEST declared key wins
    (a ``test/fixtures/**`` claim over a ``test/**`` one), with the key itself as
    the final tie-break so the answer never depends on dict order.
    """
    direct = intents.get(path)
    if direct is not None:
        return direct
    matches = [(len(declared), declared, intent) for declared, intent in intents.items() if _contains(declared, path)]
    if not matches:
        return INTENT_REWRITE
    matches.sort(reverse=True)
    return matches[0][2]


def _collision_rows(
    spec: dict[str, Any], candidate: dict[str, Any], kind: str
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Score one spec/candidate pair on the two collision classes.

    The classes are ``_cmd_sibling_collision``'s, unchanged — a shared
    source-origin id (primary) and a normalized file-path overlap
    (secondary) that is exact equality plus the stated containment
    extension: a ``recursive_glob`` (or ``directory``) entry contains
    another entry's normalized path under :func:`_contains`. No third
    similarity notion is introduced, and neither row is
    ever a bare score: each names the overlapping surface.

    Each overlap row also carries the settled INTENT of each side and the
    weighted total, so the overlap count reflects a file one plan only APPENDS
    to rather than reading it as a rewrite. ``overlap_count`` stays the raw
    number of shared files (unchanged); ``overlap_weight`` is the sum of
    :data:`INTENT_WEIGHTS` over each shared file's two intents, so an unmarked
    pair weighs exactly its raw count. Per-file intents are published when a
    side's shared entries do not share one intent.
    """
    shared_origin = sorted(spec['pointers'] & candidate['pointers'])
    exact = spec['paths'] & candidate['paths']
    contained: set[str] = set()
    for left in spec['paths']:
        for right in candidate['paths']:
            if left == right:
                continue
            if _contains(left, right):
                contained.add(right)
            elif _contains(right, left):
                contained.add(left)
    overlap = sorted(exact | contained)
    origin_row = (
        {
            'spec': spec['name'],
            'candidate_kind': kind,
            'candidate': candidate['name'],
            'shared_origin': _OVERLAP_JOIN.join(shared_origin),
        }
        if shared_origin
        else None
    )
    if not overlap:
        return origin_row, None
    spec_intents = spec.get('intents', {})
    candidate_intents = candidate.get('intents', {})
    weights: list[float] = []
    per_file: list[str] = []
    for path in overlap:
        spec_intent = _intent_for_path(path, spec_intents)
        candidate_intent = _intent_for_path(path, candidate_intents)
        weights.append(INTENT_WEIGHTS.get((spec_intent, candidate_intent), 1.0))
        per_file.append(f'{path}={spec_intent}/{candidate_intent}')
    spec_side = {_intent_for_path(path, spec_intents) for path in overlap}
    candidate_side = {_intent_for_path(path, candidate_intents) for path in overlap}
    overlap_row = {
        'spec': spec['name'],
        'candidate_kind': kind,
        'candidate': candidate['name'],
        'overlap_count': len(overlap),
        'overlap_weight': sum(weights),
        'spec_intent': spec_side.pop() if len(spec_side) == 1 else 'mixed',
        'candidate_intent': candidate_side.pop() if len(candidate_side) == 1 else 'mixed',
        'shared_file_intents': _OVERLAP_JOIN.join(per_file),
        'overlapping_files': _OVERLAP_JOIN.join(overlap),
    }
    return origin_row, overlap_row


def _spec_candidate_state(record: dict[str, Any] | None) -> str:
    """Classify one SPEC candidate into :data:`CANDIDATE_DERIVATION_STATES`.

    ``None`` is :func:`_spec_record`'s unreadable return, so it maps to
    :data:`CANDIDATE_UNREADABLE` — the state held apart from
    :data:`CANDIDATE_INDETERMINATE` because a candidate nothing could READ and a
    candidate that was read and declared nothing comparable are different facts.

    Comparability is decided from the record's ``derivation_status`` and NOT from
    the truthiness of its ``paths`` set, so this classification agrees with
    ``corpus surfaces``' published ``admits_disjointness_check`` for the same
    spec. A ``declarative`` spec that happens to resolve zero entries is
    ``comparable`` — it was compared and matched nothing, which is a checked
    negative rather than an unchecked one.
    """
    if record is None:
        return CANDIDATE_UNREADABLE
    if record['derivation_status'] in SURFACE_INDETERMINATE_STATES:
        return CANDIDATE_INDETERMINATE
    return CANDIDATE_COMPARABLE


def _live_candidate_state(record: dict[str, Any]) -> str:
    """Classify one LIVE-PLAN candidate into the same vocabulary.

    Reads the ``comparable`` flag :func:`_live_plan_records` already derives, so
    the live side's contribution rule lives in one place: a plan is comparable
    when its ``surface_source`` is ``affected_files`` or ``source_spec``, and
    indeterminate when it is ``none``. A plan whose footprint could not be read
    is ``none`` and therefore ``indeterminate``; this function never returns
    ``unreadable``, so the live kind's ``unreadable`` tally row is always zero.
    """
    return CANDIDATE_COMPARABLE if record['comparable'] else CANDIDATE_INDETERMINATE


def _candidate_indeterminate_reason(tally: dict[str, dict[str, int]]) -> str:
    """The epic-wide shortfall reason of the launch verdict, derived from a per-kind tally.

    The caller passes the GATE tally, so the reason speaks about gate
    candidates only: a spec left out of the gate population contributes
    nothing to it, whatever its surface. The empty string when every gate
    candidate declared a comparable surface. A non-empty reason names which
    kinds contributed which non-contributing state and how many, so the
    epic-wide verdict says WHY it is false. The per-candidate reason, which
    names the blocking candidates themselves, is the ``reason`` column of
    ``spec_comparisons``.

    Derived rather than composed by its reader — the enforcement site is a
    workflow doc, and a reason an LLM assembles from a count is a reason that
    can be wrong about its own payload. Both loops walk the DECLARED
    vocabularies in declared order (the state loop filtering on
    :data:`CANDIDATE_NON_CONTRIBUTING_STATES`, which is itself derived by
    subtraction), so a kind or state added later is named here with no edit and
    a zero cell contributes nothing.
    """
    parts = [
        f'{kind} {state}: {tally[kind][state]}'
        for kind in CANDIDATE_KINDS
        for state in CANDIDATE_DERIVATION_STATES
        if state in CANDIDATE_NON_CONTRIBUTING_STATES and tally[kind][state]
    ]
    if not parts:
        return ''
    return f'candidate comparison indeterminate — {", ".join(parts)}'


def cmd_corpus_cross_check(args: argparse.Namespace) -> dict[str, Any]:
    """Cross-check this epic's specs against sibling epics and live plans.

    The arm a single ledger structurally cannot perform. Three populations are
    enumerated and each is NAMED in the payload — sibling epics (active and
    archived), the live plan set, and this epic's own corpus for the
    within-corpus direction — so a ``count: 0`` states which zero it is.

    Two entries are never candidates and are left out of those populations
    BEFORE anything is counted: the queried epic's own dated archive snapshot
    (see :func:`_sibling_epic_roots`) and the plan-less sentinel's directory
    (see :func:`_live_plan_records`). Neither exclusion is silent. Every
    successful call publishes ``excluded_self_snapshot_count``,
    ``excluded_self_snapshots`` (the excluded archived directory names, sorted)
    and ``excluded_sentinel_plan_count``, so a zero in any of them is a STATED
    zero — nothing was excluded — rather than an absent key. ``epics_scanned``,
    ``plans_scanned``, ``candidate_population``, ``candidate_derivation_states``,
    ``candidates_total``, ``candidates_indeterminate``, the live-side lists and
    the determinacy verdict are all computed over the post-exclusion
    populations.

    Those figures describe the SCAN population: everything the cross-check read,
    archived siblings and finished rows included, which is what the duplicate
    work read needs. Beside it the payload publishes the GATE population — the
    part of the scan population that can still collide with a plan about to be
    launched. A sibling or own spec is a gate candidate when its row is in
    :data:`IN_FLIGHT_PLAN_STATUSES` or when something about it could not be
    read; every live plan is one. Each other spec is counted under exactly one
    :data:`GATE_EXCLUSION_REASONS` member, decided by
    :func:`_gate_outcome`: all four reasons for a sibling spec, the two
    row reasons for an own spec. A spec that stays in because its row or its
    epic status could not be read is counted as ``indeterminate`` in the gate
    tally whatever its surface declares, and its ``spec_comparisons`` reason
    names the :data:`GATE_UNREAD_CAUSES` member behind it; the scan tally keeps
    its surface state. ``gate_excluded`` carries those counts over the
    whole kind × reason cross-product, ``gate_excluded_total`` their sum,
    ``gate_population`` the per-kind gate population, and
    ``gate_candidate_derivation_states`` with ``gate_candidates_indeterminate``
    the derivation tally over it. Per kind, ``gate_population`` plus the sum of
    ``gate_excluded`` equals ``candidate_population``. The gate keys are added
    beside the scan keys; no scan key and neither match list changes.

    BOTH sides of the comparison publish a derivation-status tally over their
    whole state vocabulary. The spec side is ``spec_surface_states`` over
    :data:`SURFACE_STATES`; the candidate side is ``candidate_derivation_states``
    over the cross-product of :data:`CANDIDATE_KINDS` and
    :data:`CANDIDATE_DERIVATION_STATES`, with ``candidate_population`` stating
    what each kind's tally was computed over. Both are derived from the declared
    tuples rather than from the kinds and states actually observed, so a kind
    holding no candidate — and a state no candidate is in — publishes a stated
    zero instead of vanishing. That is what makes ``file_overlap_match_count: 0``
    readable: beside a non-zero ``candidates_indeterminate`` it is an UNCHECKED
    negative, and the payload names that rule in
    ``candidate_governing_authority``.

    The launch verdict is published per candidate rather than left to its
    reader. ``spec_comparisons`` carries one row per own spec file
    (``specs_total`` rows, an unreadable own spec included), built by
    :func:`_spec_comparison_rows`: ``comparison_determinate`` is true when no
    gate candidate other than the spec itself is indeterminate or unreadable,
    ``blocking_candidates`` and ``reason`` name the ones that are, and the
    overlap columns state how many files the spec shares with the gate
    candidate it overlaps most and whether that reaches
    :data:`OVERLAP_PROMPT_MIN_SHARED_FILES`. ``gate_overlap_matches`` is the
    subset of ``file_overlap_matches`` whose candidate is a gate candidate, row
    for row. The ``next`` admission rule reads the candidate's own row, so one
    indeterminate spec refuses only the candidates it was not compared against
    and a candidate is never admitted on a comparison that did not happen.

    ``candidate_comparison_determinate`` is the epic-wide roll-up of those
    rows: true exactly when ``gate_candidates_indeterminate`` is zero, in which
    case every row is determinate. ``candidate_indeterminate_reason`` names the
    gate candidates that were not comparable, per kind and state, and is empty
    exactly when the roll-up is true. ``candidates_indeterminate`` keeps its
    scan-population meaning and decides nothing.

    Reports candidates and applies nothing: superseding is the workflow doc's
    inline, ledger-writing act, and no spec file is ever deleted.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    root = _epic_root(args.slug, allow_archived=True)
    if not root.is_dir():
        return _error(args.slug, 'not_found', f'epic {args.slug!r} has no store tree')
    repo_root = Path(cwd_checkout_root())
    # The candidate-side tally and the population each kind's tally was computed
    # over, both keyed by the WHOLE :data:`CANDIDATE_KINDS` vocabulary and seeded
    # with the WHOLE :data:`CANDIDATE_DERIVATION_STATES` vocabulary, so a kind
    # this corpus holds no candidate of publishes stated zeros rather than
    # vanishing from the breakdown.
    candidate_tally: dict[str, dict[str, int]] = {
        kind: dict.fromkeys(CANDIDATE_DERIVATION_STATES, 0) for kind in CANDIDATE_KINDS
    }
    candidate_population = dict.fromkeys(CANDIDATE_KINDS, 0)
    # The GATE population, counted beside the scan tallies above and never
    # instead of them: each candidate the scan counts is also handed to the gate
    # tally, which files it as a gate candidate or under one exclusion reason.
    gate = _GateTally()
    own_facts = _epic_gate_facts(root, None)
    own_paths = _spec_paths(root)
    own: list[dict[str, Any]] = []
    unreadable: list[dict[str, str]] = []
    for path in own_paths:
        record = _spec_record(args.slug, path, repo_root)
        # Every own spec is a corpus_spec CANDIDATE for the other own specs, so
        # the population is counted here — over ``own_paths``, including the
        # unreadable ones, which is the population the tally must reconcile with.
        # The figure states how many own specs DECLARED a comparable surface, not
        # how many pairs formed: a single-spec corpus reports population 1 while
        # forming no pair at all, because self-comparison is excluded below.
        state = _spec_candidate_state(record)
        candidate_population[CANDIDATE_KIND_CORPUS_SPEC] += 1
        candidate_tally[CANDIDATE_KIND_CORPUS_SPEC][state] += 1
        gate.count(CANDIDATE_KIND_CORPUS_SPEC, path.name, state, _gate_outcome(path, record, own_facts))
        if record is None:
            unreadable.append({'spec': path.name, 'error': 'unreadable'})
        else:
            own.append(record)
    sibling_roots, excluded_self_snapshots = _sibling_epic_roots(args.slug)
    # The duplicate-work read must see what the epic ALREADY SHIPPED, and a
    # landed plan's spec has moved out of the flat `plans/` listing by then. The
    # archive is therefore read as an additional CANDIDATE population — the own
    # specs stay the subjects of the comparison — so a new spec that re-does
    # shipped work still collides. The gate is unaffected: a spec under
    # `plans/archive/` is by construction one whose row reached a terminal status
    # and was relocated, so it is excluded under `row_terminal` and can refuse
    # nobody.
    archived_paths, archived_state = _archived_specs(root)
    archived_records: list[dict[str, Any]] = []
    for path in archived_paths:
        record = _spec_record(args.slug, path, repo_root)
        state = _spec_candidate_state(record)
        candidate_population[CANDIDATE_KIND_CORPUS_SPEC] += 1
        candidate_tally[CANDIDATE_KIND_CORPUS_SPEC][state] += 1
        name = f'{PLANS_SUBDIR}/{PLANS_ARCHIVE_SUBDIR}/{path.name}'
        gate.count(CANDIDATE_KIND_CORPUS_SPEC, name, state, _GateOutcome(excluded=GATE_EXCLUDED_ROW_TERMINAL))
        if record is None:
            unreadable.append({'spec': name, 'error': 'unreadable'})
        else:
            # The record's comparison name is the archive-qualified one, matching
            # the gate key: a bare basename would collide with a LIVE spec of the
            # same name in another directory and make an archived match read as a
            # match on the running plan.
            archived_records.append({**record, 'name': name})
    candidates: list[tuple[str, dict[str, Any]]] = []
    for sibling_scope, sibling_root in sibling_roots:
        # Header and rows are read ONCE per sibling epic, through the same
        # ``sibling_root`` the spec read below uses.
        sibling_facts = _epic_gate_facts(sibling_root, sibling_scope)
        for path in _spec_paths(sibling_root):
            record = _spec_record(sibling_root.name, path, repo_root)
            state = _spec_candidate_state(record)
            name = f'{sibling_root.name}/{path.name}'
            candidate_population[CANDIDATE_KIND_SIBLING_EPIC_SPEC] += 1
            candidate_tally[CANDIDATE_KIND_SIBLING_EPIC_SPEC][state] += 1
            gate.count(CANDIDATE_KIND_SIBLING_EPIC_SPEC, name, state, _gate_outcome(path, record, sibling_facts))
            if record is None:
                unreadable.append({'spec': name, 'error': 'unreadable'})
            else:
                candidates.append((CANDIDATE_KIND_SIBLING_EPIC_SPEC, {**record, 'name': name}))
        # A sibling's ARCHIVED specs are duplicate-work candidates too: before
        # archival this scan saw them through `_spec_paths`, so without this the
        # duplicate check would silently weaken as siblings land. They are
        # candidates for the match lists only, and are gate-excluded as terminal.
        for path in _archived_spec_paths(sibling_root):
            record = _spec_record(sibling_root.name, path, repo_root)
            state = _spec_candidate_state(record)
            name = f'{sibling_root.name}/{PLANS_ARCHIVE_SUBDIR}/{path.name}'
            candidate_population[CANDIDATE_KIND_SIBLING_EPIC_SPEC] += 1
            candidate_tally[CANDIDATE_KIND_SIBLING_EPIC_SPEC][state] += 1
            gate.count(CANDIDATE_KIND_SIBLING_EPIC_SPEC, name, state, _GateOutcome(excluded=GATE_EXCLUDED_ROW_TERMINAL))
            if record is None:
                unreadable.append({'spec': name, 'error': 'unreadable'})
            else:
                candidates.append((CANDIDATE_KIND_SIBLING_EPIC_SPEC, {**record, 'name': name}))
    live, excluded_sentinel_plan_count = _live_plan_records(repo_root)
    for record in live:
        state = _live_candidate_state(record)
        candidate_population[CANDIDATE_KIND_LIVE_PLAN] += 1
        candidate_tally[CANDIDATE_KIND_LIVE_PLAN][state] += 1
        # A live plan is in flight by definition, so every one is a gate
        # candidate and none is ever counted under an exclusion reason.
        gate.count(CANDIDATE_KIND_LIVE_PLAN, record['name'], state, _GATE_IN_FLIGHT)
    candidates.extend((CANDIDATE_KIND_LIVE_PLAN, record) for record in live)
    candidates.extend((CANDIDATE_KIND_CORPUS_SPEC, record) for record in archived_records)
    origin_matches: list[dict[str, Any]] = []
    overlap_matches: list[dict[str, Any]] = []
    for spec in own:
        pairs = [
            *candidates,
            *((CANDIDATE_KIND_CORPUS_SPEC, other) for other in own if other['name'] != spec['name']),
        ]
        for kind, candidate in pairs:
            origin_row, overlap_row = _collision_rows(spec, candidate, kind)
            if origin_row is not None:
                origin_matches.append(origin_row)
            if overlap_row is not None:
                overlap_matches.append(overlap_row)
    # The population the file-overlap class actually COMPARED. A spec in any
    # indeterminate state declares no comparable path, so it can form no overlap
    # row at all — and without these counts a ``file_overlap_match_count: 0``
    # cannot state which zero it is: nothing collided, or nothing was comparable.
    own_surfaces = [{'spec': record['name'], 'derivation_status': record['derivation_status']} for record in own]
    own_tally = dict.fromkeys(SURFACE_STATES, 0)
    for record in own:
        own_tally[record['derivation_status']] += 1
    # Derive the OWN unreadable count from the own population, never from the
    # shared ``unreadable`` list: that list also accumulates every SIBLING epic's
    # unreadable spec above, so reading its length here would inflate this epic's
    # own tally — and ``spec_surface_states`` with it — by the sibling count.
    # ``own_paths`` minus the records that parsed IS the own-unreadable count, and
    # it is derived from the same population the rest of the tally counts.
    own_unreadable_count = len(own_paths) - len(own)
    own_tally[SURFACE_UNREADABLE] += own_unreadable_count
    comparable = [record for record in own if record['paths']]
    # The live-side population the file-overlap class actually COMPARED. A live
    # plan neither surface source supplied a surface for can form no overlap
    # row at all — the live-side analog of a spec in any
    # SURFACE_INDETERMINATE_STATES state. Without these keys a
    # ``file_overlap_match_count: 0`` over live candidates cannot state which
    # zero it is: nothing collided, or nothing was comparable. An indeterminate
    # live plan never renders as disjoint: it is named in
    # ``live_indeterminate_plans`` and counted in ``live_could_not_check_count``,
    # never in the checked-and-clean count. Each row names the source its
    # surface came from, so a plan compared through its source spec is
    # distinguishable from one compared on a captured footprint.
    live_plan_surfaces = [
        {'plan': record['name'], 'comparable': record['comparable'], 'surface_source': record['surface_source']}
        for record in live
    ]
    live_indeterminate_plans = sorted(record['name'] for record in live if not record['comparable'])
    live_comparable_records = [record for record in live if record['comparable']]
    live_matched_names = {
        row['candidate'] for row in origin_matches if row.get('candidate_kind') == CANDIDATE_KIND_LIVE_PLAN
    } | {row['candidate'] for row in overlap_matches if row.get('candidate_kind') == CANDIDATE_KIND_LIVE_PLAN}
    live_checked_and_clean = sorted(
        record['name'] for record in live_comparable_records if record['name'] not in live_matched_names
    )
    # The scan-population roll-up: how many candidates the cross-check read
    # without getting a comparable surface. It describes the scan and decides
    # nothing — the launch verdict below is derived from the gate population.
    candidates_indeterminate = sum(
        candidate_tally[kind][state] for kind in CANDIDATE_KINDS for state in CANDIDATE_NON_CONTRIBUTING_STATES
    )
    # The gate-population roll-up, hoisted because the epic-wide verdict and its
    # reason are both derived from it.
    gate_candidates_indeterminate = sum(
        gate.states[kind][state] for kind in CANDIDATE_KINDS for state in CANDIDATE_NON_CONTRIBUTING_STATES
    )
    # The overlap rows the launch gate reads: the subset of the full overlap
    # list whose candidate is a gate candidate, each row identical to its source
    # row. The full list stays the duplicate-work read's input.
    gate_keys = {member[:2] for member in gate.members}
    gate_overlap_matches = [row for row in overlap_matches if (row['candidate_kind'], row['candidate']) in gate_keys]
    spec_comparisons = _spec_comparison_rows([path.name for path in own_paths], gate, gate_overlap_matches)
    return {
        'status': 'success',
        'operation': 'corpus-cross-check',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'governing_authority': SURFACE_GOVERNING_AUTHORITY,
        'epics_scanned': len(sibling_roots),
        'plans_scanned': len(live),
        # The two never-real candidate populations left out of the figures
        # above, published on EVERY successful call so a zero states that
        # nothing was excluded. ``excluded_self_snapshots`` names the archived
        # directories recognised as this epic's own dated snapshot;
        # ``excluded_sentinel_plan_count`` counts the active-plan directories
        # whose id names no real plan. ``epics_scanned`` and ``plans_scanned``
        # are post-exclusion, so each reconciles with the count beside it.
        'excluded_self_snapshot_count': len(excluded_self_snapshots),
        'excluded_self_snapshots': excluded_self_snapshots,
        'excluded_sentinel_plan_count': excluded_sentinel_plan_count,
        'specs_total': len(own_paths),
        'specs_scanned': len(own),
        # The archived corpus the duplicate-work read additionally compares
        # against. It is deliberately NOT folded into ``specs_total``: the
        # per-spec comparison rows and the gate are computed over the LIVE corpus
        # alone, and an archived spec is a candidate rather than a subject.
        # ``archived_specs_state`` names WHICH zero: an absent archive is a
        # measured 0, an unlistable one is no observation at all.
        'archived_specs_total': len(archived_paths),
        'archived_specs_scanned': len(archived_records),
        'archived_specs_state': archived_state,
        'candidates_scanned': len(candidates),
        # The comparison's own population, beside the counts derived from it.
        'specs_comparable': len(comparable),
        'specs_indeterminate': len(own_paths) - len(comparable),
        'compared_path_count': sum(len(record['paths']) for record in own),
        'spec_surface_states': [{'derivation_status': state, 'count': own_tally[state]} for state in SURFACE_STATES],
        'spec_surfaces': own_surfaces,
        # The comparison's live population: checked-and-clean (compared, no
        # overlap and no shared origin) versus could-not-check (no comparable
        # surface), so a zero overlap over live candidates states which zero it
        # is. The indeterminate names are the population that was not checked.
        'live_plans_comparable': len(live_comparable_records),
        'live_plans_indeterminate': len(live_indeterminate_plans),
        'live_indeterminate_plans': live_indeterminate_plans,
        'live_plan_surfaces': live_plan_surfaces,
        'live_checked_and_clean_count': len(live_checked_and_clean),
        'live_checked_and_clean': live_checked_and_clean,
        'live_could_not_check_count': len(live_indeterminate_plans),
        # The CANDIDATE side of the same disclosure, broken down per
        # candidate_kind and derived from the whole state vocabulary — so a kind
        # holding no candidate, and a state no candidate is in, publish stated
        # zeros. ``candidate_population`` states what each kind's tally was
        # computed over, so every count is readable beside its denominator.
        # ``candidates_indeterminate > 0`` beside ``file_overlap_match_count: 0``
        # is an unchecked negative, never a clean pass — the rule the payload
        # names in ``candidate_governing_authority``.
        #
        # ``candidates_total`` is NOT ``candidates_scanned`` under another name,
        # and the two are deliberately both published. ``candidates_scanned``
        # counts the sibling and live candidates that were successfully READ and
        # entered the matcher's pair list; ``candidates_total`` is the whole
        # candidate population the tally was computed over — all three kinds,
        # this epic's own corpus included, and an unreadable candidate counted
        # rather than dropped. A reader comparing them sees how much of the
        # candidate population never reached the comparison.
        'candidate_governing_authority': CANDIDATE_GOVERNING_AUTHORITY,
        'candidate_kinds': list(CANDIDATE_KINDS),
        'candidate_population': [
            {'candidate_kind': kind, 'population': candidate_population[kind]} for kind in CANDIDATE_KINDS
        ],
        'candidate_derivation_states': [
            {'candidate_kind': kind, 'derivation_status': state, 'count': candidate_tally[kind][state]}
            for kind in CANDIDATE_KINDS
            for state in CANDIDATE_DERIVATION_STATES
        ],
        'candidates_total': sum(candidate_population.values()),
        'candidates_comparable': sum(candidate_tally[kind][CANDIDATE_COMPARABLE] for kind in CANDIDATE_KINDS),
        'candidates_indeterminate': candidates_indeterminate,
        # The GATE population: the part of the scan population above that can
        # still collide with a plan about to be launched. Every spec candidate
        # the scan counted is either a gate candidate or counted under exactly
        # one exclusion reason, so per kind ``gate_population`` plus the sum of
        # that kind's ``gate_excluded`` rows equals ``candidate_population``.
        # ``gate_excluded`` spans the whole kind × reason cross-product in
        # declared order, so a reason nothing fell under is a stated zero, and
        # the ``live_plan`` rows are stated zeros by construction.
        'gate_population': [{'candidate_kind': kind, 'population': gate.population[kind]} for kind in CANDIDATE_KINDS],
        'gate_excluded': [
            {'candidate_kind': kind, 'reason': reason, 'count': gate.excluded[kind][reason]}
            for kind in CANDIDATE_KINDS
            for reason in GATE_EXCLUSION_REASONS
        ],
        'gate_excluded_total': sum(sum(by_reason.values()) for by_reason in gate.excluded.values()),
        'gate_candidate_derivation_states': [
            {'candidate_kind': kind, 'derivation_status': state, 'count': gate.states[kind][state]}
            for kind in CANDIDATE_KINDS
            for state in CANDIDATE_DERIVATION_STATES
        ],
        'gate_candidates_indeterminate': gate_candidates_indeterminate,
        # The launch verdict, per candidate: one row per own spec file, stating
        # whether THAT spec was compared against every gate candidate other than
        # itself, which candidates it was not compared against and why, and how
        # many files it shares with the gate candidate it overlaps most. The
        # ``next`` admission rule reads the candidate's own row, so a field read
        # replaces arithmetic at the enforcement site. ``gate_overlap_matches``
        # is the overlap evidence those rows were computed from.
        'spec_comparisons': spec_comparisons,
        'gate_overlap_matches': gate_overlap_matches,
        # The epic-wide roll-up of the rows above, kept for a reader that wants
        # one answer for the whole corpus. It is true exactly when no gate
        # candidate is indeterminate, and then every row is determinate; the
        # reason is derived from the same gate tally, so it is empty exactly
        # when the verdict is true. Fails closed: an indeterminate gate
        # candidate makes it false even where no row names that candidate — a
        # corpus whose only own spec is the indeterminate one, or an empty one.
        'candidate_comparison_determinate': gate_candidates_indeterminate == 0,
        'candidate_indeterminate_reason': _candidate_indeterminate_reason(gate.states),
        'source_origin_match_count': len(origin_matches),
        'source_origin_matches': origin_matches,
        'file_overlap_match_count': len(overlap_matches),
        'file_overlap_matches': overlap_matches,
        'collision_detected': bool(origin_matches or overlap_matches),
        'unreadable_count': len(unreadable),
        'unreadable': unreadable,
    }


def _validate_set_verdict_args(args: argparse.Namespace) -> dict[str, Any] | None:
    """Return the rejection envelope for an invalid ``set-verdict`` call, else ``None``.

    Every grammar rule is enforced HERE, at the sole emitter, so an invalid
    combination cannot reach disk. In particular ``rescoped`` must be ``n/a``
    whenever the verdict is not ``contradicted``: allowing ``no`` there would
    manufacture a blocking state out of a corroboration.
    """
    if args.verdict not in VERDICT_VALUES:
        return _error(
            args.slug,
            'invalid_verdict',
            f'--verdict must be one of {sorted(VERDICT_VALUES)}, got: {args.verdict}',
        )
    if args.rescoped not in RESCOPED_VALUES:
        return _error(
            args.slug,
            'invalid_rescoped',
            f'--rescoped must be one of {sorted(RESCOPED_VALUES)}, got: {args.rescoped}',
        )
    if args.verdict != CONTRADICTED and args.rescoped != NOT_APPLICABLE:
        return _error(
            args.slug,
            'invalid_rescoped_combination',
            f'--rescoped must be {NOT_APPLICABLE!r} when --verdict is not {CONTRADICTED!r}, got: {args.rescoped}',
        )
    if not _CHECKED_AT_RE.match(args.checked_at):
        return _error(
            args.slug,
            'invalid_checked_at',
            f'--checked-at must be 7-40 lowercase hex characters, got: {args.checked_at}',
        )
    if not args.by.strip() or not args.evidence.strip():
        return _error(args.slug, 'wrong_parameters', '--by and --evidence must both be non-empty')
    if VERDICT_SEPARATOR in args.by or VERDICT_SEPARATOR in args.checked_at:
        return _error(
            args.slug,
            'wrong_parameters',
            f'--by and --checked-at must not contain the {VERDICT_SEPARATOR!r} separator',
        )
    # The verdict is formatted as ONE line by ``_format_verdict_line`` and read
    # back from a single ``lines[claim['verdict_line']]`` — the grammar states
    # ``evidence`` runs "to end of line". An embedded break silently violates all
    # three: ``corpus verdicts`` would return a TRUNCATED ``evidence``, the
    # trailing fragment would become stray body text under ``## Claim Labels``,
    # and a re-stamp replacing only ``verdict_line`` would leave that fragment
    # behind — so the idempotent replace stops being idempotent. ``checked_at``
    # needs no check: ``_CHECKED_AT_RE`` already admits hex only.
    #
    # The guard is phrased as ``value.splitlines() != [value]`` so it asks the
    # SAME question the reader asks. ``cmd_corpus_verdicts`` splits the spec with
    # ``str.splitlines``, which breaks on considerably more than CR/LF — ``\v``,
    # ``\f``, ``\x1c``-``\x1e``, ``\x85``, ``\u2028``, ``\u2029``. Enumerating a
    # subset of those here would admit the rest past a guard whose whole purpose
    # is to keep the value on ONE of the reader's lines, so the guard defers to
    # the same splitter rather than maintaining a second, narrower list of what
    # counts as a break.
    if any(value.splitlines() != [value] for value in (args.by, args.evidence)):
        return _error(
            args.slug,
            'wrong_parameters',
            '--by and --evidence must not contain a line separator: the verdict is one line',
        )
    return None


def _section_scope_rejection(slug: str, spec_name: str, section: dict[str, Any]) -> dict[str, Any]:
    """The rejection envelope for a ``--section-scope`` stamp that does not apply.

    Called only once the state is known NOT to be ``unreadable``, so it always
    returns an envelope. The two refusals are kept apart because their remedies
    differ: an ``absent`` section has nowhere to write and the spec must gain the
    heading first, while an ``empty`` or ``parsed`` one is readable and already has
    its correct address. Both name the observed ``claim_section_state``, so the
    caller never has to re-derive why it was refused.
    """
    state = str(section['state'])
    if state == CLAIM_SECTION_ABSENT:
        return _error(
            slug,
            'claim_section_absent',
            f'spec {spec_name!r} carries no ## Claim Labels heading to stamp',
            spec=spec_name,
            claim_section_state=state,
        )
    return _error(
        slug,
        'section_scope_not_applicable',
        f'--section-scope applies only to an {CLAIM_SECTION_UNREADABLE!r} claim section; '
        f'spec {spec_name!r} is {state!r}',
        spec=spec_name,
        claim_section_state=state,
        claims_total=len(section['claims']),
    )


def cmd_corpus_set_verdict(args: argparse.Namespace) -> dict[str, Any]:
    """Stamp one re-grounding verdict. The group's single write.

    The ONLY formatter of the verdict line in the tree. Exactly one addressing
    mode is always supplied, argparse-enforced as a required mutually exclusive
    pair:

    * ``--claim-index N`` — the ordinary address. Writes one NESTED bullet under
      the addressed claim.
    * ``--section-scope`` — the recovery address for a section the claim parser
      could not read. Writes one TOP-LEVEL bullet immediately after the heading,
      settling the SECTION rather than any one claim, and touching none of the
      claim prose. It applies ONLY to an ``unreadable`` section: an ``absent``
      one is refused with ``claim_section_absent`` and an ``empty`` or ``parsed``
      one with ``section_scope_not_applicable``, because an empty section already
      admits and a parsed one has the per-claim form as its correct address.

    Either way the write REPLACES an existing verdict bullet in place rather than
    appending a second, so re-stamping is idempotent by construction and neither
    a claim nor a section can ever carry two verdicts.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    rejection = _validate_set_verdict_args(args)
    if rejection is not None:
        return rejection
    specs = _spec_paths(_epic_root(args.slug))
    spec = next((path for path in specs if _spec_matches_row(path, args.plan)), None)
    if spec is None:
        return _error(
            args.slug,
            'spec_not_found',
            f'no spec file for plan {args.plan!r} in {PLANS_SUBDIR}/',
            available_specs=[path.name for path in specs],
        )
    text, error = _read_spec(spec)
    if text is None:
        return _error(args.slug, error, f'spec {spec.name!r} could not be read', spec=spec.name)
    lines = text.splitlines()
    section = _parse_claim_section(lines)
    claims = section['claims']
    state = str(section['state'])
    body = _format_verdict_line(
        {
            'verdict': args.verdict,
            'checked_at': args.checked_at,
            'by': args.by,
            'rescoped': args.rescoped,
            'evidence': args.evidence,
        }
    )
    if args.section_scope:
        if state != CLAIM_SECTION_UNREADABLE:
            return _section_scope_rejection(args.slug, spec.name, section)
        scope = SCOPE_SECTION
        claim_index = NO_CLAIM_INDEX
        bullet = f'- {body}'
        verdict_line = int(section['section_verdict_line'])
        insert_at = int(section['body_start'])
    else:
        if not 0 <= args.claim_index < len(claims):
            return _error(
                args.slug,
                'claim_index_out_of_range',
                f'--claim-index {args.claim_index} is outside the parsed claim list',
                spec=spec.name,
                claims_total=len(claims),
                claim_section_state=state,
                recovery=(
                    f'--section-scope stamps the section itself, and applies when '
                    f'claim_section_state is {CLAIM_SECTION_UNREADABLE!r}'
                ),
            )
        claim = claims[args.claim_index]
        scope = SCOPE_CLAIM
        claim_index = int(args.claim_index)
        bullet = f'{claim["indent"]}  - {body}'
        verdict_line = int(claim['verdict_line'])
        insert_at = int(claim['block_end'])
    replaced = verdict_line >= 0
    previous_line = lines[verdict_line].strip() if replaced else ''
    if replaced:
        lines[verdict_line] = bullet
    else:
        lines.insert(insert_at, bullet)
    spec.write_text('\n'.join(lines) + ('\n' if text.endswith('\n') else ''), encoding='utf-8')
    return {
        'status': 'success',
        'operation': 'corpus-set-verdict',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'plan': args.plan,
        'spec': spec.name,
        'scope': scope,
        'claim_index': claim_index,
        'claims_total': len(claims),
        'claim_section_state': state,
        'replaced': replaced,
        'previous_line': previous_line,
        'line': bullet.strip(),
    }


def _signal(name: str, verdict: str, evidence: str, population: str) -> dict[str, Any]:
    """Build one restart-readiness signal row.

    The four-field shape is uniform across every arm on purpose: a verdict a
    reader cannot trace back to what was observed, and to how large the observed
    set was, is exactly the confident-signal shape this verb refuses to emit.
    Field values carry no commas, so each row stays one well-formed TOON record.
    """
    return {
        'signal': name,
        'verdict': verdict,
        'evidence': evidence,
        'population': population,
    }


def _readiness_floor(verdicts: list[str]) -> str:
    """The floor over the verdicts, under :data:`READINESS_ORDER`.

    An empty set yields ``indeterminate`` rather than ``ready``:
    nothing was observed, which is not the same as everything being fine.
    """
    if not verdicts:
        return READINESS_INDETERMINATE
    return min(verdicts, key=READINESS_ORDER.index)


def _phase_signal(status_doc: dict[str, Any]) -> dict[str, Any]:
    """The epic's own phase. Never ``not_ready`` — a phase is a fact, not a hazard."""
    phase = str(status_doc.get('phase', '')).strip()
    if not phase:
        return _signal(
            'phase',
            READINESS_INDETERMINATE,
            'status.json carries no readable phase',
            'status.json: 0 phase field read',
        )
    return _signal('phase', READY, f'phase={phase}', 'status.json: 1 phase field read')


def _running_plans_signal(
    status_doc: dict[str, Any],
    unreadable_rows: Collection[str],
    unread_reason: str,
) -> dict[str, Any]:
    """In-flight plans. A restart mid-run loses the run's context, so it blocks.

    ``status_doc`` is the assembled ledger view, or ``{}`` when the ledger did not
    assemble — in which case ``unread_reason`` names why and the arm is
    ``indeterminate``. ``unreadable_rows`` names every row file the read could
    not open: a running row among the readable ones still blocks, but a queue
    with an unread row and no readable running row is ``indeterminate``, never
    ``ready`` — the unread row may be the running one.
    """
    raw = status_doc.get('plans')
    if not status_doc or not isinstance(raw, list):
        return _signal(
            'running_plans',
            READINESS_INDETERMINATE,
            unread_reason,
            'queue rows: not readable',
        )
    rows = [row for row in raw if isinstance(row, dict)]
    population = f'queue rows: {len(rows)} row(s) scanned and {len(unreadable_rows)} unreadable'
    running = sorted(str(row.get('id', '')) for row in rows if str(row.get('status', '')) == RUNNING_STATUS)
    if running:
        return _signal(
            'running_plans',
            NOT_READY,
            f'{len(running)} plan row(s) still running: {_OVERLAP_JOIN.join(running)}',
            population,
        )
    if unreadable_rows:
        return _signal(
            'running_plans',
            READINESS_INDETERMINATE,
            f'no readable row is running but {len(unreadable_rows)} row file(s) could not be read: '
            f'{_OVERLAP_JOIN.join(sorted(unreadable_rows))}',
            population,
        )
    return _signal('running_plans', READY, 'no plan row is running', population)


#: The neutral outcome states of the bidirectional queue<->spec reconciliation
#: read. They are deliberately NOT the readiness vocabulary and NOT the invariant
#: vocabulary: :func:`_read_queue_spec_reconciliation` is shared by two callers
#: that grade the same facts into different words, so the shared seam names the
#: STATE and each caller owns the translation.
RECONCILE_NOT_ENUMERABLE = 'not_enumerable'
RECONCILE_UNREADABLE = 'unreadable'
RECONCILE_ORPHANED = 'orphaned'
RECONCILE_RECONCILED = 'reconciled'


def _read_queue_spec_reconciliation(slug: str) -> tuple[str, str, str]:
    """Read the bidirectional queue<->spec reconciliation as a neutral triple.

    The one branch body behind both :func:`_invariant_queue_spec` (the compact
    stage's invariant) and :func:`_corpus_signal` (the restart-check's readiness
    signal). Consumes ``corpus enumerate`` rather than re-deriving the corpus.

    The check that BITES: a count match alone passes with a mismatched pair, so
    both directions are read — no row without a spec AND no spec without a row.
    An unreadable spec OUTRANKS an orphan: a corpus that could not be fully read
    is unobservable, not reconciled-badly, so it yields
    :data:`RECONCILE_UNREADABLE` even when the readable part also reconciles
    badly.

    Returns:
        ``(state, evidence, population)``. ``state`` is one of
        :data:`RECONCILE_NOT_ENUMERABLE`, :data:`RECONCILE_UNREADABLE`,
        :data:`RECONCILE_ORPHANED` or :data:`RECONCILE_RECONCILED`; the other two
        elements are the caller-agnostic prose each caller passes through
        unchanged.
    """
    result = cmd_corpus_enumerate(argparse.Namespace(slug=slug))
    if result.get('status') != 'success':
        return (
            RECONCILE_NOT_ENUMERABLE,
            f'corpus enumerate could not run: {result.get("error", "unknown")}',
            'queue rows and spec files: not enumerable',
        )
    population = f'{result["rows_total"]} queue row(s) and {result["specs_total"]} spec file(s)'
    if result['unreadable_row_count']:
        return (
            RECONCILE_UNREADABLE,
            f'{result["unreadable_row_count"]} queue row file(s) could not be read',
            population,
        )
    if result['unreadable_count']:
        return (
            RECONCILE_UNREADABLE,
            f'{result["unreadable_count"]} spec file(s) could not be read',
            population,
        )
    orphan_rows = result['rows_without_spec_count']
    orphan_specs = result['specs_without_row_count']
    if orphan_rows or orphan_specs:
        return (
            RECONCILE_ORPHANED,
            f'{orphan_rows} row(s) without a spec and {orphan_specs} spec(s) without a row',
            population,
        )
    return RECONCILE_RECONCILED, 'queue and specs reconcile both ways', population


EMIT_STATE_TRUE = 'true'
EMIT_STATE_FALSE = 'false'
EMIT_STATE_UNKNOWN = 'unknown'
EMIT_STATE_VALUES = (EMIT_STATE_TRUE, EMIT_STATE_FALSE, EMIT_STATE_UNKNOWN)

#: The machine-readable emit-record prefix a decision-log message carries. The
#: workflow's Step 6 writes one `emit-record: PLAN-NN ...` line per emit round,
#: because the older free-prose `emit decision:` message is not reliably
#: machine-recognisable (the prose after it names shortfall plans too).
EMIT_RECORD_PREFIX = 'emit-record:'

EMIT_LOG_PRESENT = 'present'
EMIT_LOG_ABSENT = 'absent'
EMIT_LOG_UNREADABLE = 'unreadable'
EMIT_LOG_STATES = (EMIT_LOG_PRESENT, EMIT_LOG_ABSENT, EMIT_LOG_UNREADABLE)


def _read_emit_records(slug: str) -> tuple[list[str] | None, str, str]:
    """Read the decision log's emit records as plan ids.

    Returns ``(plan_ids, log_state, reason)``. ``log_state`` is ``present`` when
    the log was read (including a read that found no emit record), ``absent``
    when the log file does not exist, and ``unreadable`` when it exists but
    cannot be read — the last also returns ``None`` for the ids so a caller never
    reads a failed read as "no emit". An absent log carries a reason naming the
    path: it holds no record, so a caller must decide over the queue rather than
    read the empty id list as "no emit".
    """
    try:
        log_path = plan_logging.get_log_path(slug, 'decision', store=ORCHESTRATOR_STORE)
    except OrchestratorStoreUnavailable as error:
        return None, EMIT_LOG_UNREADABLE, f'the decision-log path is unavailable: {error}'
    if not log_path.exists():
        return (
            [],
            EMIT_LOG_ABSENT,
            f'the decision log is absent ({log_path}); a staged or unreadable row may hold an emit it never recorded',
        )
    try:
        content = log_path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as error:
        return None, EMIT_LOG_UNREADABLE, f'the decision log could not be read: {error}'
    plan_ids: list[str] = []
    for line in content.splitlines():
        match = plan_logging.HEADER_PATTERN.match(line)
        if match is None:
            continue
        message = match.group(4).strip()
        if not message.startswith(EMIT_RECORD_PREFIX):
            continue
        plan_ids.extend(re.findall(PLAN_ID_SEGMENT, message[len(EMIT_RECORD_PREFIX) :]))
    return plan_ids, EMIT_LOG_PRESENT, ''


def cmd_emit_state(args: argparse.Namespace) -> dict[str, Any]:
    """Report whether an emit may be outstanding, and the in-flight slot figure.

    The deterministic read the ``next`` verb's Step 4 slot count and operator
    question consume. It counts ``launched`` and ``running`` rows TOGETHER — the
    slot figure is ``N − R`` over both — and derives ``outstanding_emit`` from
    the decision log's ``emit-record:`` lines against the queue rows: an emitted
    plan whose row is still ``staged`` is an emit the operator has not yet
    confirmed, so the count of free slots may be short. An unreadable decision
    log reports ``outstanding_emit: unknown`` (never ``false``), so ``next``
    asks the operator rather than reading a failed read as no emit. An absent
    decision log is the same hedge while a ``staged`` (or unreadable) row exists
    — an emit it never recorded cannot be ruled out — and only a queue with no
    staged row lets it report ``false``.

    Read-only. Refuses an unsafe slug and an unreadable ledger like every other
    queue reader.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    ledger = _read_ledger(args.slug, allow_archived=True)
    refusal = _ledger_refusal(args.slug, ledger)
    if refusal is not None:
        return refusal
    rows = _ordered_plans(ledger.document)
    statuses = {str(row.get('id', '')): str(row.get('status', '')) for row in rows if str(row.get('id', ''))}
    unreadable_ids = _unreadable_row_ids(ledger.unreadable_rows)
    launched = sorted(plan_id for plan_id, status in statuses.items() if status == 'launched')
    running = sorted(plan_id for plan_id, status in statuses.items() if status == RUNNING_STATUS)
    staged = sorted(plan_id for plan_id, status in statuses.items() if status == 'staged')
    emit_ids, log_state, reason = _read_emit_records(args.slug)
    if emit_ids is None:
        outstanding = EMIT_STATE_UNKNOWN
        outstanding_plans: list[str] = []
    else:
        outstanding_plans = sorted({plan_id for plan_id in emit_ids if statuses.get(plan_id) == 'staged'})
        # A provable outstanding emit wins: the staged row is a fact whatever
        # else could not be read. Only when no emit is provable does an
        # unreadable row make the verdict unknown — never `false`.
        unresolved = {plan_id for plan_id in emit_ids if plan_id in unreadable_ids}
        if outstanding_plans:
            outstanding = EMIT_STATE_TRUE
        elif unresolved:
            outstanding = EMIT_STATE_UNKNOWN
            reason = 'an emitted plan row could not be read: ' + _OVERLAP_JOIN.join(sorted(unresolved))
        elif log_state == EMIT_LOG_ABSENT and (staged or unreadable_ids):
            # The log holds no record because it was never read, so it cannot
            # contradict a staged row: that row may be an emit the operator has
            # not confirmed. Fail closed to unknown rather than clear (ADR-019).
            outstanding = EMIT_STATE_UNKNOWN
        else:
            outstanding = EMIT_STATE_FALSE
            reason = ''
    return {
        'status': 'success',
        'operation': 'emit-state',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'governing_authority': SURFACE_GOVERNING_AUTHORITY,
        'rows_scanned': len(statuses),
        'launched_count': len(launched),
        'running_count': len(running),
        'in_flight_count': len(launched) + len(running),
        'launched': launched,
        'running': running,
        'emit_log_state': log_state,
        'emit_record_plan_count': len(set(emit_ids or [])),
        'unreadable_row_count': len(unreadable_ids),
        'capacity_determinate': not unreadable_ids,
        'capacity_reason': (
            '' if not unreadable_ids else 'one or more queue rows could not be read; the in-flight count may be short'
        ),
        'outstanding_emit': outstanding,
        'outstanding_emit_plans': outstanding_plans,
        'outstanding_emit_reason': reason,
    }


def _corpus_signal(slug: str) -> dict[str, Any]:
    """Corpus reconciliation as a restart-readiness signal.

    Maps :func:`_read_queue_spec_reconciliation`'s neutral state into the
    readiness vocabulary: an unobservable corpus (not enumerable, or not fully
    readable) is ``indeterminate`` rather than ``not_ready`` — the *unobserved is
    not failed* rule the other readiness signals hold.
    """
    state, evidence, population = _read_queue_spec_reconciliation(slug)
    verdict = {
        RECONCILE_NOT_ENUMERABLE: READINESS_INDETERMINATE,
        RECONCILE_UNREADABLE: READINESS_INDETERMINATE,
        RECONCILE_ORPHANED: NOT_READY,
        RECONCILE_RECONCILED: READY,
    }[state]
    return _signal('corpus_reconciliation', verdict, evidence, population)


def _inbox_signal(slug: str) -> dict[str, Any]:
    """Inbox drain state, scored on the drainable set from ``inbox list``.

    The reading is delegated to :func:`cmd_inbox_list`, so ``live_count``,
    ``closed_senders`` and ``invalid_count`` come from the same
    :func:`_live_count`/validation rows the drain itself enumerates — no second
    derivation lives here. An absent ``inbox/`` is *could not look*, not
    *nothing queued* — it renders as ``missing`` and yields ``indeterminate``,
    never a confident ``ready``. A partially observed archive is the same kind
    of could-not-look: ``archive_readable: False`` beside an empty queue is
    unobservable closure, never proof of EMPTY or FINISHED.
    """
    counts = inbox_counts(_epic_root(slug, allow_archived=True) / INBOX_SUBDIR)
    if not counts.present:
        return _signal(
            'inbox',
            READINESS_INDETERMINATE,
            'inbox/ is absent so the queue could not be looked at',
            'inbox/: missing',
        )
    listed = cmd_inbox_list(argparse.Namespace(slug=slug))
    if listed.get('status') != 'success':
        return _signal(
            'inbox',
            READINESS_INDETERMINATE,
            'inbox/ could not be enumerated so drain readiness is unobservable',
            'inbox/: unreadable',
        )
    if listed.get('inbox_state') != 'present':
        return _signal(
            'inbox',
            READINESS_INDETERMINATE,
            'inbox/ is absent so the queue could not be looked at',
            'inbox/: missing',
        )
    live_count = int(listed.get('live_count', 0))
    invalid_count = int(listed.get('invalid_count', 0))
    total = int(listed.get('count', 0))
    closed_senders = list(listed.get('closed_senders', []))
    population = (
        f'inbox/: {live_count} live of {total} total and {len(closed_senders)} closed and {invalid_count} invalid'
    )
    if live_count:
        return _signal('inbox', NOT_READY, f'{live_count} message(s) still queued', population)
    if invalid_count:
        return _signal(
            'inbox',
            NOT_READY,
            f'BLOCKED: {invalid_count} invalid message(s) decline the drain',
            population,
        )
    if not listed.get('archive_readable', True):
        return _signal(
            'inbox',
            READINESS_INDETERMINATE,
            'archive/ could not be fully checked so closure is unobservable',
            population,
        )
    if closed_senders:
        names = '; '.join(closed_senders)
        return _signal(
            'inbox',
            READY,
            f'FINISHED: {len(closed_senders)} sender(s) closed ({names}) with no live message',
            population,
        )
    return _signal('inbox', READY, 'EMPTY: no live and no invalid message', population)


def _worktree_signal(store_checkout: Path) -> dict[str, Any]:
    """Repository HEAD plus worktree cleanliness, read from the STORE's checkout.

    One signal, since the sha without the cleanliness is not an observation a
    restart decision can use.

    The read targets ``store_checkout`` — the checkout that HOLDS the store, as
    ``orchestrator resolve-path`` publishes it — and never the process's cwd.
    With ``orchestrator.use_worktree`` on, the ledger accumulates in the shared
    ledger worktree while the session runs in the primary checkout, so a cwd
    read reported the primary tree clean beside hundreds of pending ledger paths
    — the fail-open this signal used to carry. The store checkout is where a
    restart's ledger state actually sits, so that is what a restart decision
    observes.

    A store checkout this read cannot reach is ``indeterminate``, never
    ``ready``: an unobservable cleanliness is not a clean one.
    """
    if not store_checkout.is_dir():
        return _signal(
            'worktree',
            READINESS_INDETERMINATE,
            f'the store checkout {store_checkout} is absent, so its worktree state could not be read',
            f'git status --porcelain: unobservable at {store_checkout}',
        )
    head, head_error = _git_read('head-sha', directory=store_checkout)
    if head is None:
        return _signal('worktree', READINESS_INDETERMINATE, head_error, f'git: not readable at {store_checkout}')
    porcelain, porcelain_error = _git_read('worktree-status', directory=store_checkout)
    if porcelain is None:
        return _signal('worktree', READINESS_INDETERMINATE, porcelain_error, f'git: not readable at {store_checkout}')
    changed = [line for line in porcelain.splitlines() if line.strip()]
    population = f'git status --porcelain: {len(changed)} changed path(s) at {head} in {store_checkout}'
    if changed:
        return _signal('worktree', NOT_READY, f'{len(changed)} uncommitted path(s) at {head}', population)
    return _signal('worktree', READY, f'clean worktree at {head}', population)


def _parity_signal(verdict: str, evidence: str, population: str) -> dict[str, Any]:
    """Build the ``registry_parity`` row, folding any comma a read value carries.

    A version name is read from a file this component does not write, so it is
    folded rather than trusted to keep the row one well-formed TOON record.
    """
    return _signal('registry_parity', verdict, evidence.replace(',', ';'), population.replace(',', ';'))


def _pinned_versions(rows: list[dict[str, str | None]]) -> str:
    """Every distinct version the registry rows pin, in version order, for evidence."""
    pinned = {value for row in rows for value in (row.get('install_path_version'), row.get('version')) if value}
    return ' / '.join(sorted(pinned, key=plugin_registry.version_key)) or 'no readable version'


def _cache_parity_signal(rows: list[dict[str, str | None]], version: str, population: str) -> dict[str, Any]:
    """Score the cache against a registry and an executor that already agree on ``version``.

    A cache that cannot be read, or whose newest version directory names another
    version, is ``indeterminate``: the pin and the executor agree, so nothing is
    demonstrably behind, yet the three stores were not seen to agree.
    """
    cache_root = plugin_registry.default_cache_root()
    newest = {
        bundle: plugin_registry.newest_cache_version(cache_root / bundle)
        for bundle in sorted({str(row['bundle']) for row in rows})
    }
    population = f'{population} and cache: {len(newest)} bundle directory(ies) read'
    unread = [bundle for bundle, found in newest.items() if found is None]
    if unread:
        return _parity_signal(
            READINESS_INDETERMINATE,
            f'the registry and the executor agree on {version} but the cache holds no readable version '
            f'directory for: {_OVERLAP_JOIN.join(unread)}',
            population,
        )
    differing = [f'{bundle}={found}' for bundle, found in newest.items() if found != version]
    if differing:
        return _parity_signal(
            READINESS_INDETERMINATE,
            f'the registry and the executor agree on {version} but the newest cache version differs: '
            f'{_OVERLAP_JOIN.join(differing)}',
            population,
        )
    return _parity_signal(
        READY,
        f'the registry pin and the executor version and the newest cache version all read {version}',
        population,
    )


def _executor_stamp_note(executor_state: str, executor_version: str | None) -> str:
    """The executor-side absence to append when the registry read cannot answer.

    The registry branches return before the stamp branches, so without this a run
    whose registry is unreadable never learns that its executor could not state a
    version. ``''`` when the stamp is an ordinary version (nothing to add).
    """
    if executor_state == plugin_registry.EXECUTOR_VERSION_EMPTY:
        return '; the executor also carries an empty version stamp (a pre-sentinel executor that named no version)'
    if executor_version == _UNVERSIONED_STAMP:
        return f'; the executor is also stamped {_UNVERSIONED_STAMP} (no version was readable when it was generated)'
    return ''


def _registry_parity_signal() -> dict[str, Any]:
    """Whether a restarted session would load the version the executor was generated at.

    Reads the plugin registry, the executor and the cache through the shared
    reader (``plugin_registry``), at the locations that module states, and
    compares the registry pin against the executor version:

    - ``ready`` — the registry pin, the executor version and the newest cache
      version directory all name one version.
    - ``not_ready`` — the registry is pinned BEHIND the executor. This is the
      arm's only definite hazard, and its evidence names both versions and the
      repin command.
    - ``indeterminate`` — everything else.
    """
    registry_state, rows = plugin_registry.read_registry(plugin_registry.default_registry_path())
    executor_state, executor_version = plugin_registry.read_executor_version(
        plugin_registry.default_executor_path(Path(cwd_checkout_root()))
    )
    population = (
        f'registry: {len(rows)} plan-marshall scope entr(y/ies) read ({registry_state}) '
        f'and executor version: {executor_state}'
    )
    if registry_state == plugin_registry.REGISTRY_NO_PLAN_MARSHALL_ENTRY:
        return _parity_signal(
            READINESS_INDETERMINATE,
            'plan-marshall is not installed through the plugin registry so there is no pin to compare'
            + _executor_stamp_note(executor_state, executor_version),
            population,
        )
    if registry_state != plugin_registry.REGISTRY_OK:
        return _parity_signal(
            READINESS_INDETERMINATE,
            f'the plugin registry could not be read ({registry_state})'
            + _executor_stamp_note(executor_state, executor_version),
            population,
        )
    if executor_state == plugin_registry.EXECUTOR_VERSION_EMPTY:
        # An empty stamp is a specific, actionable defect rather than a generic
        # unreadable store: the executor was generated when nothing readable
        # supplied a version. Name the cause and the remedy — the generator now
        # stamps ``unversioned`` and says which reads came back empty — so a
        # restart decision can act on it instead of reporting "unanswerable".
        return _parity_signal(
            READINESS_INDETERMINATE,
            'the executor carries an empty version stamp (empty): it was generated without a readable '
            'version and cannot be ordered against the registry pin; regenerate the executor so it stamps '
            'unversioned and the reason it could not read one',
            population,
        )
    if executor_version == _UNVERSIONED_STAMP:
        # The stamp this codebase now writes when nothing readable supplied a
        # version. It was READ, so the generic tail would report it as a version
        # that merely could not be ordered — the same silence, for the case the
        # empty arm exists to explain.
        return _parity_signal(
            READINESS_INDETERMINATE,
            'the executor is stamped unversioned: no version was readable when it was generated, so it '
            'cannot be ordered against the registry pin; regenerate the executor where its manifest is '
            'readable so the pin and the executor agree',
            population,
        )
    if executor_state != plugin_registry.EXECUTOR_VERSION_FOUND or executor_version is None:
        return _parity_signal(
            READINESS_INDETERMINATE,
            f'the executor version could not be read ({executor_state})',
            population,
        )
    parity = plugin_registry.classify_parity(rows, executor_version)
    pinned = _pinned_versions(rows)
    if parity == plugin_registry.PARITY_IN_PARITY:
        return _cache_parity_signal(rows, executor_version, population)
    if parity == plugin_registry.PARITY_BEHIND:
        return _parity_signal(
            NOT_READY,
            f'the registry pins {pinned} which is behind the executor version {executor_version}; '
            f'repin with: {REGISTRY_REPIN_COMMAND} (the command exists in the plan-marshall '
            'meta-repository only - ADR-020)',
            population,
        )
    if parity == plugin_registry.PARITY_AHEAD:
        return _parity_signal(
            READINESS_INDETERMINATE,
            f'the registry pins {pinned} which is ahead of the executor version {executor_version}; '
            'regenerate the executor so it states the version the registry pins',
            population,
        )
    return _parity_signal(
        READINESS_INDETERMINATE,
        f'the registry pin ({pinned}) could not be ordered against the executor version {executor_version}',
        population,
    )


def cmd_cleanup_restart_check(args: argparse.Namespace) -> dict[str, Any]:
    """Report whether the session is safe to restart. Read-only.

    One row per signal, each carrying its own verdict, its own evidence, and the
    population it was derived from, plus the sample instant. Every row's verdict
    is a member of :data:`READINESS_ORDER`, and the overall verdict is the floor
    over all of them. Every unreadable or unobservable arm resolves to
    ``indeterminate`` and never to ``not_ready``.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    root = _epic_root(args.slug, allow_archived=True)
    if not root.is_dir():
        return _error(args.slug, 'not_found', f'epic {args.slug!r} has no store tree')
    ledger = assemble_view(root)
    status_doc = dict(ledger.document) if ledger.state == LEDGER_OK else {}
    # The phase is a HEADER fact, readable on the monolithic layout too; only the
    # queue is refused there, and it resolves to indeterminate naming why.
    header_state, header, _ = read_header(root)
    phase_doc = header if header_state in (LEDGER_OK, LEDGER_LEGACY) else {}
    # Signal field values carry no commas (see :func:`_signal`), and a parse
    # error's detail can, so the evidence folds them.
    unread_reason = (
        'the plan queue could not be read'
        if ledger.state == LEDGER_OK
        else f'the plan queue could not be read (ledger {ledger.state}: {ledger.detail})'.replace(',', ';')
    )
    signals = [
        _phase_signal(phase_doc),
        _running_plans_signal(status_doc, _unreadable_row_names(ledger), unread_reason),
        _corpus_signal(args.slug),
        _inbox_signal(args.slug),
        _worktree_signal(get_orchestrator_store_root().parent),
        _registry_parity_signal(),
    ]
    scored = [row['verdict'] for row in signals]
    return {
        'status': 'success',
        'operation': 'cleanup-restart-check',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'sampled_at': now_utc_iso(),
        'verdict': _readiness_floor(scored),
        'signals_total': len(signals),
        'signals_scored': len(scored),
        'signals': signals,
    }


def _queue_cell(value: str) -> str:
    """Escape one value for a markdown table cell.

    A bare pipe would open a spurious column and a newline would end the row, so
    both are neutralised — the pipe escaped, the newline folded to a space. File
    paths carry neither, so this only ever fires on a pathological surface entry.
    """
    return value.replace('|', r'\|').replace('\n', ' ').strip()


def _row_surface(spec: Path | None, repo_root: Path) -> str:
    """Resolve one row's Surface cell from its spec's ``## Expected Surface``.

    The Surface column is derivable — from the FILESYSTEM, not ``status.json`` —
    so it is regenerated like the rest. Resolved through :func:`_spec_claim`, the
    single reader, so this cell and ``corpus cross-check``'s collision input
    cannot resolve a DIFFERENT surface for the same spec. They can still PROJECT
    that one resolution differently, and for a ``derived`` spec that resolves
    entries they do: this cell renders the resolved paths, while the collision
    input withholds them behind :func:`_spec_record`'s admits gate. Same
    resolution, two projections — the property the single reader buys is the
    first, never the second.

    Each *which zero is this* case is a named marker rather than an empty cell,
    and the empty cases are told apart by the reader's own derivation class
    rather than collapsed into one ``(no expected surface)`` string that read as
    "collides with nothing":

    * ``(spec missing)`` — the row names a spec that is not on disk.
    * ``(spec unreadable)`` — the spec is present but could not be read.
    * ``(no expected surface section)`` — the spec declares no such section at
      all. This is the state a candidate is INDETERMINATE on, never disjoint.
    * ``(prose)`` / ``(derived)`` — a section IS present; the reader resolved no
      path entry from it, or the spec declares its surface a function of other
      plans'. Both are stated, so a reader can tell an unresolvable declaration
      from an absent one.
    """
    if spec is None:
        return '(spec missing)'
    text, _ = _read_spec(spec)
    if text is None:
        return '(spec unreadable)'
    claim = _spec_claim(spec, repo_root)
    if claim is None:
        return '(no expected surface section)'
    paths = sorted(_claimed_paths(claim))
    if not paths:
        return f'({claim.spec_class})'
    return _queue_cell(_SURFACE_JOIN.join(paths))


def _live_rows(view: dict[str, Any]) -> list[dict[str, Any]]:
    """The queue rows that belong in the LIVE Ordered Queue, in ``(seq, id)`` order."""
    return [row for row in _ordered_plans(view) if str(row.get('status', '')) not in LIVE_QUEUE_EXCLUDED_STATUSES]


def _row_lane(row: dict[str, Any]) -> str:
    """The row's execution lane, defaulting to :data:`LANE_PLAN_MARSHALL`.

    A row staged before the field existed carries no ``lane`` key, and an empty
    value is likewise "unstated": both read as the default, so the lane
    vocabulary's meaning for the existing corpus is unchanged.
    """
    lane = str(row.get('lane', '') or '')
    return lane if lane in VALID_LANE_VOCABULARY else LANE_PLAN_MARSHALL


def _runbook_plan_name(row: dict[str, Any]) -> str:
    """The lane plan name a runbook row's derived names are built from.

    A thin alias of the lane's single derivation
    (:func:`_orchestrator_inbox.runbook_plan_name`), so the emit branch, the
    landing correlation and the start detector all resolve the same name from one
    spelling rather than from three copies that could drift.
    """
    return runbook_plan_name(row)


def _started_not_transitioned(plans: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Report every staged RUNBOOK row whose lane worktree already exists.

    A runbook-lane row is transitioned to ``running`` by the operator when the
    lane starts, exactly as a ``/plan-marshall`` row is. The lane, however,
    creates its worktree in its own step 2 — before any transition — so a
    ``staged`` row beside a live worktree is a START that was never recorded.
    Reading the filesystem is how ``status`` names that state without asking the
    operator to remember it.

    REPORTS only: nothing is written and no row is transitioned. The transition
    stays the operator's decision, and a detector that moved the row would
    silently manufacture the confirmation it exists to request.
    """
    worktrees = get_worktree_root()
    findings: list[dict[str, str]] = []
    for plan in plans:
        if str(plan.get('status', '')) != 'staged' or _row_lane(plan) != LANE_RUNBOOK:
            continue
        plan_name = _runbook_plan_name(plan)
        worktree = worktrees / plan_name
        if worktree.is_dir():
            findings.append({'id': str(plan.get('id', '')), 'plan': plan_name, 'worktree': str(worktree)})
    return findings


def _resolve_row_surfaces(view: dict[str, Any], root: Path) -> dict[str, str]:
    """Resolve the Surface cell of every LIVE row from its staged spec.

    The impure half of the render: it lists ``plans/`` and reads each live row's
    spec through the single reader, so :func:`render_queue_view` can stay a pure
    function of already-resolved inputs. Keyed by the row's own ``id``. Only live
    rows are resolved, because only live rows are rendered.
    """
    specs = _spec_paths(root)
    repo_root = Path(cwd_checkout_root())
    surfaces: dict[str, str] = {}
    for row in _live_rows(view):
        plan_id = str(row.get('id', ''))
        spec = next((path for path in specs if plan_id and _spec_matches_row(path, plan_id)), None)
        surfaces[plan_id] = _row_surface(spec, repo_root)
    return surfaces


def _build_ordered_queue(status_doc: dict[str, Any], surfaces: dict[str, str]) -> str:
    """Render the LIVE Ordered Queue table from the ledger view and resolved surfaces.

    Only non-terminal rows appear, BY CONSTRUCTION: a shipped row belongs in its
    landing record and a row that closed without shipping is finished either
    way, so neither is live (:data:`LIVE_QUEUE_EXCLUDED_STATUSES`). Rows render in
    ``(seq, id)`` order. The six columns are all derivable — order, plan id,
    workstream, status and lane from the row file; the surface from each row's
    spec, resolved by :func:`_resolve_row_surfaces`. Per-row narrative (a
    sequencing caveat, a park reason) is NOT here — it lives in ``epic.md``'s
    hand-written queue annotations, which no regeneration touches.

    ⛔ The Plan cell is the ROW's own ``id``, never a re-derivation from the
    matched spec's filename. The row carries the exact id string as data, so
    re-deriving one from the file the row matched is both unnecessary and the
    source of the suffixed-id collapse: a filename-derived identity is read back
    through the plan-id grammar, where a letter-suffixed id has no legal form and
    is absorbed onto its unsuffixed sibling. Reading the field the queue already
    holds cannot conflate two rows whatever their ids look like.
    """
    header = '| # | Plan | Workstream | Status | Surface (expected) | Lane |'
    divider = '|---|------|------------|--------|--------------------|------|'
    lines = [header, divider]
    live = _live_rows(status_doc)
    if not live:
        lines.append('| — | (empty) | — | — | — | — |')
        return '\n'.join(lines)
    for position, row in enumerate(live, start=1):
        plan_id = str(row.get('id', ''))
        plan_cell = _queue_cell(plan_id or '?')
        workstream = _queue_cell(str(row.get('workstream', '') or '?'))
        status_cell = _queue_cell(str(row.get('status', '') or '?'))
        lane_cell = _queue_cell(_row_lane(row))
        surface = surfaces.get(plan_id, '(spec missing)')
        lines.append(f'| {position} | {plan_cell} | {workstream} | {status_cell} | {surface} | {lane_cell} |')
    return '\n'.join(lines)


def render_queue_view(
    view: dict[str, Any],
    specs: dict[str, str],
    *,
    slug: str,
    archived: dict[str, Any] | None = None,
) -> str:
    """Render the full ``queue-view.md`` text. PURE and DETERMINISTIC.

    The one renderer of the generated view: START HERE and the Ordered Queue,
    under a fixed header comment that says the file is generated, is never
    hand-edited, and is resolved on a merge conflict by running
    ``orchestrator regenerate-view --slug {slug}`` and ``git add``. It reads no
    file, no clock and no environment, so two machines rendering the same ledger
    state produce byte-identical text — which is what makes a merge conflict in
    the committed view carry no information, and regeneration its complete
    remedy.

    Args:
        view: The epic's assembled ledger view (:func:`_read_ledger`).
        specs: The staged-spec Surface cell of every live row, keyed by plan id,
            as :func:`_resolve_row_surfaces` resolves it.
        slug: The epic slug the header comment's remedy names.
    """
    title = str(view.get('title', '') or slug)
    parts = [
        _VIEW_HEADER.format(slug=slug),
        '',
        f'# Queue view: {title}',
        '',
        '## START HERE',
        '',
        _build_summary(view, archived=archived),
        '',
        '## Ordered Queue',
        '',
        _build_ordered_queue(view, specs),
        '',
    ]
    return '\n'.join(parts)


def _committed_view_matches(root: Path, rendered: str) -> bool:
    """Whether the committed ``queue-view.md`` is byte-identical to ``rendered``.

    A read for ``resume-summary``'s ``view_current``. An absent or unreadable
    file is ``False``: there is no current view to point at.
    """
    try:
        return view_path(root).read_bytes() == rendered.encode('utf-8')
    except OSError:
        return False


@dataclass(frozen=True)
class _ViewWrite:
    """The outcome of one :func:`_write_queue_view` call.

    ``refusal`` is the error envelope when the view could not be rendered from a
    fully-readable ledger (nothing was written); otherwise ``written`` says
    whether the file changed.
    """

    written: bool = False
    refusal: dict[str, Any] | None = None


def _write_queue_view(slug: str, root: Path) -> _ViewWrite:
    """Render the ledger at ``root`` and write ``queue-view.md`` atomically. The ONE writer.

    ``regenerate-view``, ``compact`` and ``migrate-layout`` all write the view
    through here, so there is exactly one code path that writes it.

    The render input is the assembled ledger alone — the existing view's CONTENT
    never feeds it, so conflict markers a merge left in ``queue-view.md`` are
    simply overwritten. The existing bytes are compared only to report
    ``written: false`` for a no-op rewrite.

    Refuses, writing NOTHING, when the ledger is absent, in the monolithic layout,
    or not fully readable — including a single row file that could not be read.
    A row file holding git conflict markers from a genuine duplicate id is the
    case this protects: regenerating around it would publish a view that hides
    the source conflict, so the conflict stays visible and is resolved first.
    """
    ledger = assemble_view(root)
    refusal = _ledger_refusal(slug, ledger)
    if refusal is not None:
        return _ViewWrite(refusal=refusal)
    unreadable = _unreadable_row_names(ledger)
    if unreadable:
        reasons = '; '.join(f'{row.get("file", "")}: {row.get("reason", "")}' for row in ledger.unreadable_rows)
        return _ViewWrite(
            refusal=_error(
                slug,
                'row_unreadable',
                f'{len(unreadable)} queue row file(s) could not be read ({reasons}); resolve the source file(s) '
                'first — queue-view.md was NOT written, so a genuine source conflict is not hidden behind a render',
                unreadable_rows=unreadable,
            )
        )
    rendered = render_queue_view(
        ledger.document,
        _resolve_row_surfaces(ledger.document, root),
        slug=slug,
        archived=_archived_counts(root),
    )
    if _committed_view_matches(root, rendered):
        return _ViewWrite(written=False)
    target = view_path(root)
    tmp_path = target.with_name(f'.{target.name}.{os.getpid()}.tmp')
    tmp_path.write_text(rendered, encoding='utf-8')
    os.replace(str(tmp_path), str(target))
    return _ViewWrite(written=True)


def cmd_regenerate_view(args: argparse.Namespace) -> dict[str, Any]:
    """Write the generated ``queue-view.md`` from the ledger. The regenerate-on-conflict verb.

    ``queue-view.md`` is derived, so a merge conflict in it carries no
    information: the rule is never to merge it by hand, but to merge the source
    files, run this verb on the merged tree, and ``git add`` the result. It
    writes atomically through :func:`_write_queue_view` and returns ``written``
    — ``false`` when the file was already byte-identical to a fresh render.

    It refuses an unsafe slug (``invalid_slug``), an absent active tree
    (``not_found``), a monolithic-layout ledger (``legacy_layout``), and a ledger
    whose header or any row file cannot be read (``ledger_unreadable`` /
    ``row_unreadable``, naming the file) — writing nothing in every case, so a
    genuine source conflict is never papered over by a regeneration.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    root = _epic_root(args.slug)
    if not root.is_dir():
        return _error(args.slug, 'not_found', f'epic {args.slug!r} has no active store tree')
    outcome = _write_queue_view(args.slug, root)
    if outcome.refusal is not None:
        return outcome.refusal
    return {
        'status': 'success',
        'operation': 'regenerate-view',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'view': view_path(root).name,
        'written': outcome.written,
    }


def _marker_indices(lines: list[str], name: str) -> tuple[int, int]:
    """Return the ``(begin, end)`` line indices of one GENERATED block's markers.

    Two shapes are returned when the block is not fully delimited: ``(-1, -1)``
    when the begin marker is absent, and ``(begin_idx, -1)`` when a begin marker
    is present but no matching end marker follows it. The end is only ever
    searched for AFTER the begin, so an end marker that precedes the begin is not
    a distinct case — it is simply not seen. The match is the WHOLE stripped line
    equalling the marker, so a marker quoted mid-sentence is never mistaken for
    the real one.
    """
    begin = _begin_marker(name)
    end = _end_marker(name)
    begin_idx = next((index for index, line in enumerate(lines) if line.strip() == begin), -1)
    if begin_idx < 0:
        return (-1, -1)
    end_idx = next((index for index in range(begin_idx + 1, len(lines)) if lines[index].strip() == end), -1)
    return (begin_idx, end_idx)


#: The per-block outcomes :func:`_strip_generated_block` reports. ``removed`` —
#: the marker pair (and its guidance comment) was cut out; ``absent`` — the
#: epic.md carries no begin marker for the block, so there was nothing to cut;
#: ``incomplete`` — a begin marker with no end marker after it. An incomplete
#: pair is left untouched and reported: guessing where the block ends would risk
#: cutting hand-written text.
STRIP_REMOVED = 'removed'
STRIP_ABSENT = 'absent'
STRIP_INCOMPLETE = 'incomplete'


def _guidance_comment_start(lines: list[str], begin_idx: int) -> int:
    """The first line of the generated-block guidance comment above ``begin_idx``, or ``-1``.

    Walks back over blank lines to the nearest non-blank line; when that line
    closes an HTML comment, walks back to the comment's opening line, and
    accepts it only when that opening line starts with
    :data:`_GENERATED_GUIDANCE_OPENER`. Any other comment — or none — yields
    ``-1``, so a hand-written comment above a block is never removed.
    """
    index = begin_idx - 1
    while index >= 0 and not lines[index].strip():
        index -= 1
    if index < 0 or not lines[index].rstrip().endswith('-->'):
        return -1
    while index >= 0:
        stripped = lines[index].lstrip()
        if stripped.startswith('<!--'):
            return index if stripped.startswith(_GENERATED_GUIDANCE_OPENER) else -1
        index -= 1
    return -1


def _strip_generated_block(lines: list[str], name: str) -> tuple[list[str], str]:
    """Cut one GENERATED block, and the guidance comment above it, out of ``lines``.

    The cut span runs from the guidance comment (when present) or the begin
    marker, through the end marker, plus ONE following blank line — the
    separator that belonged to the block — so the surrounding hand-written text
    is rejoined with the spacing it had on either side. Every line outside that
    span is returned byte-identical.
    """
    begin_idx, end_idx = _marker_indices(lines, name)
    if begin_idx < 0:
        return lines, STRIP_ABSENT
    if end_idx < 0:
        return lines, STRIP_INCOMPLETE
    comment_idx = _guidance_comment_start(lines, begin_idx)
    start = comment_idx if comment_idx >= 0 else begin_idx
    stop = end_idx + 1
    if stop < len(lines) and not lines[stop].strip() and stop + 1 < len(lines):
        stop += 1
    return lines[:start] + lines[stop:], STRIP_REMOVED


def _strip_generated_blocks(text: str) -> tuple[str, list[dict[str, str]]]:
    """Remove every :data:`GENERATED_BLOCKS` block from an ``epic.md`` text.

    Returns the new text and one ``{block, outcome}`` row per block, in
    :data:`GENERATED_BLOCKS` order. Splitting on ``\\n`` keeps a trailing newline
    as a trailing element, so the re-joined text is byte-identical when no block
    was removed.
    """
    lines = text.split('\n')
    outcomes: list[dict[str, str]] = []
    for name in GENERATED_BLOCKS:
        lines, outcome = _strip_generated_block(lines, name)
        outcomes.append({'block': name, 'outcome': outcome})
    return '\n'.join(lines), outcomes


def _invariant(name: str, verdict: str, evidence: str, population: str) -> dict[str, Any]:
    """Build one compact-stage invariant row, in the restart-check signal shape.

    ``verdict`` is ``ok`` | ``violated`` | ``indeterminate``. An unobservable
    check resolves to ``indeterminate`` and never to ``violated`` — the same
    *unobserved is not failed* rule the readiness signals hold.
    """
    return {'invariant': name, 'verdict': verdict, 'evidence': evidence, 'population': population}


def _invariant_queue_spec(slug: str) -> dict[str, Any]:
    """Bidirectional queue <-> spec reconciliation as a compact-stage invariant.

    Maps :func:`_read_queue_spec_reconciliation`'s neutral state into the
    invariant vocabulary: an unobservable corpus (not enumerable, or not fully
    readable) is ``indeterminate`` rather than ``violated`` — a corpus that could
    not be fully read is unobserved, not reconciled-badly.
    """
    state, evidence, population = _read_queue_spec_reconciliation(slug)
    verdict = {
        RECONCILE_NOT_ENUMERABLE: 'indeterminate',
        RECONCILE_UNREADABLE: 'indeterminate',
        RECONCILE_ORPHANED: 'violated',
        RECONCILE_RECONCILED: 'ok',
    }[state]
    return _invariant('queue_spec_bidirectional', verdict, evidence, population)


def _settled_headings(text: str) -> set[str]:
    """Extract the heading texts of ``settled.md``, fence-aware.

    A relocation pointer names its destination heading in double quotes; this is
    the set that pointer is resolved against. Any heading level resolves, because
    ``settled.md`` was written under the earlier contract and a pointer into a
    ``###`` subsection must keep resolving.
    """
    lines = text.split('\n')
    fenced = _fenced_mask(lines)
    return {
        line.strip().strip('#').strip()
        for index, line in enumerate(lines)
        if not fenced[index] and _HEADING_RE.match(line)
    }


def _history_headings(text: str) -> set[str]:
    """Extract the ``##`` heading texts of ``history.md``, fence-aware.

    The relocation target named by a ``history.md`` pointer is a TOP-LEVEL
    section: ``cleanup`` Phase B appends a settled section to the end of
    ``history.md`` under its ``##`` heading, and a pointer into a ``###``
    subsection would resolve against a heading nobody wrote as a destination.
    Only ``##`` therefore counts here, while ``settled.md`` keeps the wider
    heading rule its earlier pointers were written against.
    """
    lines = text.split('\n')
    fenced = _fenced_mask(lines)
    return {
        match.group('title').strip()
        for index, line in enumerate(lines)
        if not fenced[index] and (match := _SECTION_HEADING_RE.match(line))
    }


def _invariant_pointers_reachable(epic_text: str, root: Path) -> dict[str, Any]:
    """Assert every settled-narrative relocation pointer RESOLVES.

    A reader following the old path must land on the content, not on absence, so
    each pointer's named heading must exist in the file the pointer names —
    ``settled.md`` for a pre-existing pointer, ``history.md`` for one written
    under the cleanup Phase B target. A pointer is a LINE of its own: the scanner
    matches :data:`_RELOCATION_POINTER_RE` from the line's first non-space
    character, so the pointer shape quoted mid-sentence is prose and is never
    demanded to resolve. No pointer is the common case (nothing relocated yet) and
    resolves to ``ok``; a pointer whose target file is absent or whose heading is
    missing is ``violated``; an unreadable target file is ``indeterminate``.
    """
    wanted: dict[str, set[str]] = {}
    lines = epic_text.split('\n')
    fenced = _fenced_mask(lines)
    for match in _RELOCATION_POINTER_RE.finditer(epic_text):
        line_index = epic_text.count('\n', 0, match.start())
        if fenced[line_index]:
            # A pointer inside a fenced example is illustrative text, not a
            # relocation: the heading scanners already skip fenced headings, so
            # checking a fenced pointer would report the example as violated.
            continue
        target = match.group('target_a') or match.group('target_b')
        wanted.setdefault(target, set()).add(match.group('heading'))
    total = sum(len(headings) for headings in wanted.values())
    population = f'{total} relocation pointer(s) in epic.md across {len(wanted)} target file(s)'
    if not wanted:
        return _invariant(
            'relocated_pointer_reachable',
            'ok',
            'no settled-narrative relocation pointer to resolve',
            population,
        )
    violations: list[str] = []
    unreadable: list[str] = []
    for target in sorted(wanted):
        headings = wanted[target]
        path = root / target
        if not path.is_file():
            violations.append(f'{len(headings)} pointer(s) name {target}, which is absent')
            continue
        text, _ = _read_spec(path)
        if text is None:
            unreadable.append(target)
            continue
        present = _settled_headings(text) if target == FILE_SETTLED else _history_headings(text)
        missing = sorted(heading for heading in headings if heading not in present)
        if missing:
            violations.append(f'{len(missing)} pointer(s) resolve to no {target} heading: {", ".join(missing)}')
    if violations:
        return _invariant('relocated_pointer_reachable', 'violated', '; '.join(violations), population)
    if unreadable:
        return _invariant(
            'relocated_pointer_reachable',
            'indeterminate',
            f'{", ".join(unreadable)} could not be read',
            population,
        )
    return _invariant(
        'relocated_pointer_reachable',
        'ok',
        'every relocation pointer resolves to a heading of the file it names',
        population,
    )


#: A top-level (``##``) section heading, used to enumerate the narrative
#: sections the compact stage abstains from. ``##`` followed by ``#`` is a
#: level-3 heading and does not match, so annotation subsections are folded into
#: their parent rather than listed apart.
_SECTION_HEADING_RE = re.compile(r'^ {0,3}##[ \t]+(?P<title>.*?)(?:[ \t]+#+)?[ \t]*$')


def _abstained_sections(text: str) -> list[dict[str, str]]:
    """Name every ``##`` section of ``epic.md``, each preserved verbatim.

    ``compact`` makes no ``epic.md`` write, so every section is an abstention —
    and every one is still NAMED, because a report that lists only what changed
    cannot be told apart from one that silently dropped something. Headings
    inside a fenced block are not sections and are not listed.
    """
    lines = text.split('\n')
    fenced = _fenced_mask(lines)
    return [
        {'section': match.group('title').strip(), 'treatment': TREATMENT_PRESERVED}
        for index, line in enumerate(lines)
        if not fenced[index] and (match := _SECTION_HEADING_RE.match(line))
    ]


# --- the relocation-candidate detector ---------------------------------------
#
# ``cleanup`` Phase B relocates every ``epic.md`` entry whose subject is CLOSED
# to the end of ``history.md``, and until this detector existed nothing measured
# whether a pass delivered that: an entry whose referenced plan ids are all
# terminal could sit in ``epic.md`` for months with no report naming it. The
# detector is READ-ONLY and is the stage's whole answer to that — the stage still
# writes nothing to ``epic.md``, and the relocation, the split of a mixed entry
# and the keep marker stay the orchestrator's inline acts under the
# direct-file-write carve-out.

#: The narrative sections whose entries the detector examines, in report order.
#: They are the two sections ``cleanup`` Phase B relocates a settled entry out
#: of, so they are the only ones where an unrelocated settled entry is a defect.
RELOCATION_SECTIONS = ('Open Defects', 'Watches')

#: The disposition an entry that already carries a relocation pointer has.
DISPOSITION_RELOCATED = 'relocated'
#: The disposition an entry the orchestrator deliberately retained has, carrying
#: its reason from :data:`KEEP_REASONS`.
DISPOSITION_KEPT = 'kept'
#: The under-delivery signal: the entry qualified for relocation and was neither
#: relocated nor kept, so a pass that should have moved it did not.
DISPOSITION_CANDIDATE = 'candidate'
#: The row the detector could not grade. NEVER ``kept``: no disposition is
#: inferred from silence. A keep marker it cannot read through, a readable marker
#: that CONTRADICTS the entry's own qualification, and the entries it cannot place
#: at all (an id with no row, a row at an unknown status, an id left unplaced by an
#: unreadable archive, an ambiguous or unreadable carrier spec) all resolve here
#: rather than to a disposition nobody wrote — and the row's ``unclassified_reason``
#: says which.
DISPOSITION_UNCLASSIFIED = 'unclassified'
RELOCATION_DISPOSITIONS = (
    DISPOSITION_RELOCATED,
    DISPOSITION_KEPT,
    DISPOSITION_CANDIDATE,
    DISPOSITION_UNCLASSIFIED,
)

#: Why a row the detector could not grade is ``unclassified`` — the row's
#: ``unclassified_reason`` field. It is a closed vocabulary so the report is
#: machine-readable and a reader is not left to parse prose: ``no_row`` (the entry
#: names an id with neither a live nor an archived row), ``status_unknown`` (the
#: row exists at a status in neither the live nor the terminal set),
#: ``archive_unlisted`` (the id is unknown, but the archive that could have held it
#: was not fully read — the affirmative ``no_row`` would be a fact the detector
#: never observed), and the two carrier states below. The two marker tokens keep
#: the distinction a reader repairs by: ``keep_marker_unreadable`` is a marker the
#: detector cannot read through, and ``keep_marker_contradictory`` is a READABLE
#: marker whose reason contradicts how the entry qualified.
UNCLASSIFIED_NO_ROW = 'no_row'
UNCLASSIFIED_STATUS_UNKNOWN = 'status_unknown'
UNCLASSIFIED_ARCHIVE_UNLISTED = 'archive_unlisted'
UNCLASSIFIED_CARRIER_AMBIGUOUS = 'carrier_ambiguous'
UNCLASSIFIED_CARRIER_UNREADABLE = 'carrier_unreadable'
UNCLASSIFIED_KEEP_MARKER_UNREADABLE = 'keep_marker_unreadable'
UNCLASSIFIED_KEEP_MARKER_CONTRADICTORY = 'keep_marker_contradictory'

#: The four verdicts :func:`_carrier_verdict` answers. ``carried`` and
#: ``not_carried`` are answered facts; ``ambiguous`` (more than one live plan
#: carries the entry, or a live plan's spec matches more than one file) and
#: ``unreadable`` (a live plan's spec is absent or undecodable) are the two states
#: in which the detector does not know, and neither is read as ``not_carried``.
CARRIER_CARRIED = 'carried'
CARRIER_NOT_CARRIED = 'not_carried'
CARRIER_AMBIGUOUS = 'ambiguous'
CARRIER_UNREADABLE = 'unreadable'

#: The one keep reason a CARRIER-ONLY qualification can contradict: an entry that
#: qualified precisely by being carried cannot be kept for a live plan that has not
#: carried it. Named so the contradiction is checked against one spelling.
KEEP_REASON_LIVE_PLAN_NOT_CARRYING = 'live_plan_not_carrying'

#: The closed vocabulary a keep marker's reason is drawn from, sorted so the
#: report and the documents state one order. Each reason names WHY a qualifying
#: entry was not relocated: ``open_item`` — its subject is still open even though
#: its plan ids are terminal; ``owed_outside`` — it carries a fact that appears
#: nowhere else and is still owed outside the ledger; ``live_plan_not_carrying`` —
#: a live plan it names has not absorbed it yet.
KEEP_REASONS = (KEEP_REASON_LIVE_PLAN_NOT_CARRYING, 'open_item', 'owed_outside')

#: The two scan states the detector reports. ``not_examined`` is the ANSWERED
#: absence — the stage refused before it read ``epic.md`` — and it is never a
#: zero candidate count, because a pass that did not look and a pass that looked
#: and found nothing are different facts.
RELOCATION_SCAN_EXAMINED = 'examined'
RELOCATION_SCAN_NOT_EXAMINED = 'not_examined'

#: The keep marker the ORCHESTRATOR writes at an entry it decides to retain:
#: ``[keep: {reason} — {why}]``, on a line of its OWN inside the entry so a reader
#: of ``epic.md`` sees the decision beside the entry it is about. The reason is
#: the first word after ``keep:`` and must be a member of :data:`KEEP_REASONS`;
#: the prose after the em dash is free text and is never parsed.
#:
#: The match is ANCHORED to a line of its own — only leading whitespace, an
#: enclosing block quote's ``>`` prefix and a list marker may precede it — because
#: an entry legitimately QUOTES the marker shape while discussing it, and a
#: Markdown link whose label happens to look like a marker is a link, not the
#: orchestrator's decision. The closing bracket is not the first ``]`` on the line:
#: the prose after the em dash is FREE TEXT, so a why that contains a link or a
#: bracket of its own is part of the marker, not the end of it
#: (:func:`_keep_marker_reason` balances them). A ``[keep: {reason}](url)`` label
#: is the one shape refused outright, which is what keeps a markdown link a link.
_KEEP_MARKER_OPEN_RE = re.compile(rf'^[ \t]*(?:>[ \t]*)?(?:{_LIST_MARKER}[ \t]+)?\[keep:')

#: A plan id as PROSE carries it — the ``PLAN-``-prefixed half only. The bare
#: ``{SLUG}-{DIGITS}`` half is worn by the external citations this epic's entries
#: routinely carry (``CWE-1333``, ``RFC-8259``), so a prose scan keyed on it
#: would read a standards citation as a plan.
_PLAN_ID_PROSE_RE = re.compile(PLAN_ID_PREFIXED_SEGMENT)

#: A top-level list item, at COLUMN 0, in any of the three bullet markers or the
#: two ordered-list markers ``epic.md`` may be written with. Whitespace after the
#: marker is a SPACE OR A TAB: CommonMark accepts both, and a tab-led item that a
#: space-only pattern does not see merges into the entry above it, or is dropped
#: after a blank line, with no row and no count. The 0-3 space
#: CommonMark allowance is deliberately NOT applied: an indented item is a CHILD
#: of the entry above it (this epic's Open Defects carry nested notes that way),
#: so admitting one here would split one entry into several and count the same
#: subject twice.
_ENTRY_BULLET_RE = re.compile(rf'^(?P<marker>{_LIST_MARKER})[ \t]+(?P<body>.*)$')

#: A top-level block quote, at COLUMN 0 — the shape a relocated origin can be left
#: in when nothing but the pointer remains. Only a POINTER line
#: (:data:`_RELOCATION_POINTER_RE`) among the quoted lines opens an entry of its
#: own: a pointer placed directly under a bullet belongs to the origin it points
#: FROM, and folding it into the entry above would report that entry as
#: ``relocated`` while losing the pointer's own origin entirely. Every OTHER quoted
#: line — a multi-line blockquote's second line, a bare ``>`` spacer — continues the
#: entry above it (or opens one where the section starts with the quote), which is
#: how it read before the pointer rule existed; opening an entry per quoted line
#: would split one blockquote into a ``candidate`` row per line and inflate
#: ``entries_examined``, while dropping a leading quote would lose its plan ids.
_ENTRY_QUOTE_RE = re.compile(r'^> ?')

#: A LEVEL-ONE heading. It ends the current ``##`` section: an appendix or a new
#: top-level part is not a continuation of ``## Open Defects``, so a bullet under it
#: must never be reported as one of that section's entries.
_LEVEL_ONE_HEADING_RE = re.compile(r'^ {0,3}#(?:[ \t]|$)')

#: Width the report's ``entry`` cell is capped at. The cell locates the entry; the
#: full text is in ``epic.md`` at the reported ``line``.
_ENTRY_LABEL_WIDTH = 160


def _narrative_entries(text: str) -> tuple[list[dict[str, Any]], set[str]]:
    """Split ``epic.md`` into the entries of the examined sections, fence-aware.

    An entry starts at a column-0 list item — ``-``, ``*``, ``+`` or an ordered
    ``1.`` / ``1)`` marker — of a section named in :data:`RELOCATION_SECTIONS` and
    runs through its continuation lines — nested bullets, indented keep markers —
    until the next entry, a heading, or the end of the document. A column-0 block
    quote opens an entry of its own ONLY when it carries a relocation pointer: that
    is the shape a relocated origin is left in when nothing but the pointer
    remains, and a pointer line written directly under a bullet must not be absorbed
    into the bullet above it. Every other quoted line — a blockquote's second line,
    a bare ``>`` spacer — continues the entry above it (and opens one where none is
    open yet), so a multi-line quote stays one entry and no quoted plan id is
    dropped without a row.

    A blank line is a POSSIBLE boundary, so the decision waits for the next line:
    an INDENTED line below it is still that entry's continuation, as is a keep
    marker written at column 0 on a line of its own (the marker is written under
    its bullet even when the blank line separates them), as is a QUOTED line (a
    blockquote is a continuation of the subject above it), while any other column-0
    line below it starts something new. A heading BELOW the ``##`` level ends an
    entry without changing the section, so an annotation subsection folds back
    into the section that carries it; a LEVEL-ONE heading ends the section itself.

    Returns ``(entries, present_sections)``: one ``{section, line, text}`` row per
    entry, with ``section`` in the canonical spelling :data:`RELOCATION_SECTIONS`
    carries, and the case-folded titles of every ``##`` heading the document
    holds — so a section with no entry is told apart from a section the document
    does not have. Headings and bullets inside a fenced block are neither.
    """
    canonical = {name.casefold(): name for name in RELOCATION_SECTIONS}
    lines = text.split('\n')
    fenced = _fenced_mask(lines)
    entries: list[dict[str, Any]] = []
    present: set[str] = set()
    section = ''
    current: dict[str, Any] | None = None
    after_blank = False
    for index, line in enumerate(lines):
        if fenced[index]:
            continue
        heading = _SECTION_HEADING_RE.match(line)
        if heading:
            title = heading.group('title').strip()
            present.add(title.casefold())
            section = canonical.get(title.casefold(), '')
            current = None
            after_blank = False
            continue
        if _HEADING_RE.match(line):
            current = None
            after_blank = False
            if _LEVEL_ONE_HEADING_RE.match(line):
                # An appendix is not a continuation of the section above it.
                section = ''
            continue
        if not line.strip():
            after_blank = current is not None
            continue
        if _ENTRY_BULLET_RE.match(line):
            # A column-0 list item ALWAYS starts an entry: it is never a continuation.
            current = None
            after_blank = False
            if section:
                current = {'section': section, 'line': index + 1, 'lines': [line]}
                entries.append(current)
            continue
        if _ENTRY_QUOTE_RE.match(line):
            # A POINTER line opens its own origin: a pointer written under a bullet
            # points FROM that bullet, and reading it as the bullet's continuation
            # would report the bullet as relocated. Any other quoted line — a
            # multi-line blockquote's later line, a bare `>` spacer — is a
            # continuation of the entry above it, and when there is no entry above
            # (the section opens with a quote) it opens one, so a plan id written in
            # a leading quote is never dropped without a row.
            if _RELOCATION_POINTER_RE.match(line) or current is None:
                current = None
                after_blank = False
                if section:
                    current = {'section': section, 'line': index + 1, 'lines': [line]}
                    entries.append(current)
                continue
            current['lines'].append(line)
            after_blank = False
            continue
        if current is not None and (not after_blank or line[:1].isspace() or _own_line_keep_marker(line)):
            current['lines'].append(line)
            after_blank = False
            continue
        current = None
        after_blank = False
    return (
        [{'section': entry['section'], 'line': entry['line'], 'text': '\n'.join(entry['lines'])} for entry in entries],
        present,
    )


def _entry_label(text: str) -> str:
    """The entry's first line, without its list marker, capped at the report width."""
    first = text.split('\n', 1)[0]
    item = _ENTRY_BULLET_RE.match(first)
    body = item.group('body').strip() if item else first.strip()
    if len(body) <= _ENTRY_LABEL_WIDTH:
        return body
    return body[: _ENTRY_LABEL_WIDTH - 1].rstrip() + '…'


def _plan_ids_in(text: str) -> list[str]:
    """The distinct plan ids an entry names, in first-mention order."""
    return list(dict.fromkeys(_PLAN_ID_PROSE_RE.findall(text)))


def _keep_marker_reason(line: str) -> str | None:
    """The free-text why of a keep-marker line, or ``None`` when the line is not one.

    The marker's closing bracket is the one that balances every bracket opened in
    the why, so a why holding ``[PR](url)`` is part of the marker. The opener is
    anchored to a line of its own — behind nothing but indentation, an enclosing
    ``>`` and a list marker — so a marker quoted mid-sentence, or inside a code
    span, is prose and is never read as the orchestrator's act.

    A ``[keep: …](url)`` label IS a link, not the marker, and it is refused at the
    one bracket that closes the label: that bracket is followed directly by ``(``.
    Refusing the whole line (rather than accepting a later ``]``) is what keeps the
    trailing-bracket shape from being read as a decision.

    A why whose brackets do not balance (``[keep: owed_outside — see the
    [operator]``) is still free text: with no balanced closing bracket in reach, the
    LAST ``]`` on the line closes the marker, so a stray ``[`` never makes the
    decision invisible.
    """
    opened = _KEEP_MARKER_OPEN_RE.match(line)
    if opened is None:
        return None
    rest = line[opened.end() :]
    depth = 0
    for position, character in enumerate(rest):
        if character == '[':
            depth += 1
        elif character == ']':
            if depth:
                depth -= 1
                continue
            if rest[position + 1 : position + 2] == '(':
                return None
            return rest[:position]
    last = rest.rfind(']')
    if last < 0 or rest[last + 1 : last + 2] == '(':
        return None
    return rest[:last]


def _own_line_keep_marker(line: str) -> bool:
    """Whether ``line`` is a keep marker on a line of its own."""
    return _keep_marker_reason(line) is not None


def _keep_reason(text: str) -> str | None:
    """The keep reason an entry declares, or ``None`` when it declares none.

    ``''`` is the third answer and it is load-bearing: a marker whose reason is
    outside :data:`KEEP_REASONS` is a marker the detector cannot read through, and
    it resolves the entry to ``unclassified`` rather than to a guessed ``kept``.
    """
    for line in text.split('\n'):
        why = _keep_marker_reason(line)
        if why is None:
            continue
        words = why.split()
        return words[0] if words and words[0] in KEEP_REASONS else ''
    return None


def _marker_contradicts_qualification(text: str, *, carried_only: bool) -> bool:
    """Whether a READABLE keep marker contradicts a CARRIER-ONLY qualification.

    The one derivation of the predicate: an entry that qualified precisely by
    being carried cannot be kept for :data:`KEEP_REASON_LIVE_PLAN_NOT_CARRYING`,
    which says the live plan has NOT absorbed it. Both the disposition and its
    unclassified reason read this, so the two can never disagree.
    """
    return carried_only and _keep_reason(text) == KEEP_REASON_LIVE_PLAN_NOT_CARRYING


def _disposition(text: str, *, carried_only: bool) -> str:
    """Grade one qualifying entry's own text into a disposition.

    A relocation pointer wins over a keep marker: the pointer is the record of an
    act already performed, and a marker beside it contradicts it. With no pointer,
    the marker decides — and a marker the detector cannot read through is
    ``unclassified``, never a disposition nobody wrote.

    ``carried_only`` says the entry qualified ONLY because a live plan already
    carries it. Such an entry cannot be kept for
    :data:`KEEP_REASON_LIVE_PLAN_NOT_CARRYING` — that reason says the live plan has
    NOT absorbed it, which is the opposite of how the entry qualified — so the
    contradictory marker is ``unclassified`` rather than a ``kept`` that would hide
    a relocation the carrier has already absorbed.
    """
    if _RELOCATION_POINTER_RE.search(text):
        return DISPOSITION_RELOCATED
    reason = _keep_reason(text)
    if reason is None:
        return DISPOSITION_CANDIDATE
    if _marker_contradicts_qualification(text, carried_only=carried_only):
        return DISPOSITION_UNCLASSIFIED
    return DISPOSITION_KEPT if reason else DISPOSITION_UNCLASSIFIED


def _names_plan_id(text: str, plan_id: str) -> bool:
    """Whether ``text`` names ``plan_id`` as a WHOLE id, not as a prefix of a longer one.

    A raw substring test reads ``PLAN-LB-185`` as a mention of ``PLAN-LB-18``, so the
    match carries the same trailing terminator the plan-id grammar does: the id must
    not be followed by another alphanumeric.
    """
    return re.search(rf'{re.escape(plan_id)}(?![0-9A-Za-z])', text) is not None


def _carrier_verdict(root: Path, first_id: str, plan_ids: list[str], live_ids: set[str]) -> tuple[str, str]:
    """Whether a LIVE plan the entry names already carries the entry's subject.

    The reference check the report used: take the entry's FIRST plan id, then test
    whether the spec of any OTHER live plan the entry names CONTAINS that id. The
    first id is excluded because a spec names its own plan id by construction, so
    including it would qualify every entry that mentions any live plan at all.

    A mention is the carrier test, deliberately: a spec that names the id is the
    plan's own statement of the work it absorbs, and a stricter rule — a named
    section, a citation shape — would be a second grammar no document defines.

    Returns ``(verdict, detail)`` with verdict one of :data:`CARRIER_CARRIED`,
    :data:`CARRIER_NOT_CARRIED`, :data:`CARRIER_AMBIGUOUS` or
    :data:`CARRIER_UNREADABLE`. An unobserved spec is NOT a carrier and NOT a
    silent no: a live plan whose spec is missing, ambiguous or undecodable leaves
    its contribution to the entry unknown, so the entry is reported
    ``carrier_unreadable`` / ``carrier_ambiguous`` rather than dropped. That holds
    beside a READ carrier too: one spec that names the entry does not discharge a
    second spec nobody could read, because that spec could be the second carrier.
    More than one carrier is ambiguous too — the entry is carried twice, which the
    detector cannot grade.
    """
    carriers: list[str] = []
    ambiguous: list[str] = []
    unreadable: list[str] = []
    for plan_id in plan_ids:
        if plan_id == first_id or plan_id not in live_ids:
            continue
        spec, state = _spec_for_row(root, plan_id)
        if state == 'ambiguous':
            ambiguous.append(plan_id)
            continue
        if spec is None:
            unreadable.append(plan_id)
            continue
        spec_text, _ = _read_spec(spec)
        if spec_text is None:
            unreadable.append(plan_id)
            continue
        if _names_plan_id(spec_text, first_id):
            carriers.append(plan_id)
    if len(carriers) > 1:
        return CARRIER_AMBIGUOUS, ', '.join(carriers)
    if ambiguous:
        return CARRIER_AMBIGUOUS, ', '.join(ambiguous)
    if unreadable:
        return CARRIER_UNREADABLE, ', '.join(unreadable)
    if carriers:
        return CARRIER_CARRIED, carriers[0]
    return CARRIER_NOT_CARRIED, ''


def _unresolvable_id(
    plan_ids: list[str],
    terminal_ids: set[str],
    live_ids: set[str],
    known_ids: set[str],
    *,
    archive_complete: bool,
) -> tuple[str, str] | None:
    """The first plan id the ledger cannot place, with the reason, or ``None``.

    An id with neither a live nor an archived row is ``no_row``; an id whose row
    exists but sits at a status in neither :data:`LIVE_PLAN_STATUSES` nor
    :data:`TERMINAL_PLAN_STATUSES` is ``status_unknown``. Both make the entry
    UNCLASSIFIABLE rather than unqualified: the detector cannot tell whether the
    subject is settled, so it reports the entry instead of dropping it.

    ``archive_complete`` is what keeps ``no_row`` an OBSERVED fact: when the
    archive could not be listed, or carried a row that could not be read, an id the
    archive might hold is ``archive_unlisted`` — the report's own
    ``relocation_archive_state`` qualifies it, and the row never claims a row
    nobody could have seen.
    """
    for plan_id in plan_ids:
        if plan_id in terminal_ids or plan_id in live_ids:
            continue
        if plan_id in known_ids:
            return UNCLASSIFIED_STATUS_UNKNOWN, plan_id
        if not archive_complete:
            return UNCLASSIFIED_ARCHIVE_UNLISTED, plan_id
        return UNCLASSIFIED_NO_ROW, plan_id
    return None


def _unclassified_reason(text: str, *, carried_only: bool) -> str:
    """Why a QUALIFYING entry's ``unclassified`` disposition was reached.

    Two states, two repairs: a readable marker whose reason contradicts the
    qualification is ``keep_marker_contradictory`` (fix the marker), while a marker
    the detector cannot read through is ``keep_marker_unreadable`` (fix the
    grammar).
    """
    if _marker_contradicts_qualification(text, carried_only=carried_only):
        return UNCLASSIFIED_KEEP_MARKER_CONTRADICTORY
    return UNCLASSIFIED_KEEP_MARKER_UNREADABLE


def _candidate_row(
    entry: dict[str, Any],
    plan_ids: list[str],
    disposition: str,
    unclassified_reason: str,
    keep_reason: str,
) -> dict[str, Any]:
    """One ``relocation_candidates`` row."""
    return {
        'section': entry['section'],
        'line': entry['line'],
        'plan_ids': '; '.join(plan_ids),
        'disposition': disposition,
        'keep_reason': keep_reason,
        'unclassified_reason': unclassified_reason,
        'entry': _entry_label(entry['text']),
    }


def _relocation_candidates(
    epic_text: str,
    root: Path,
    rows: list[dict[str, Any]],
    archived_rows: QueueRead,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Enumerate the entries that qualify for relocation, with their dispositions.

    An entry QUALIFIES when it names at least one plan id and either every named
    plan id is terminal — a live row at a terminal status, or an archived row,
    which is terminal by construction — or a live plan it names already carries
    its first id (:func:`_carrier_verdict`). Qualification is the population the
    report's dispositions are computed over.

    An entry the detector cannot CLASSIFY is reported, never dropped: one whose
    plan id has no row at all (``no_row``), whose row sits at an unknown status
    (``status_unknown``), whose id is unknown while the archive was not fully read
    (``archive_unlisted``), or whose carrier spec is ambiguous or unreadable
    (``carrier_ambiguous`` / ``carrier_unreadable``) is a row with disposition
    ``unclassified`` and that token in its ``unclassified_reason`` field, counted
    in ``relocation_unclassified_count``. An entry whose live plan simply has not
    absorbed it yet is neither qualified nor unclassified: that plan is still
    working, and nothing has been dropped.

    The DISPOSITION is graded BEFORE the ids are resolved, so a pointer or a keep
    marker settles an entry naming an id this ledger cannot place: such an entry
    reads ``relocated`` or ``kept`` and is not reported ``no_row``. An entry
    carrying neither — including one whose marker the detector cannot read through
    — is graded on its ids as above. A settled entry joins the population only when
    its ids or a carrier qualify it; one that places nowhere is still reported with
    its disposition, because qualification is a property of the ids and the
    carrier, not of the disposition.

    Returns ``(candidates, population)``. Each candidate row carries ``section``,
    ``line``, ``plan_ids``, ``disposition``, ``keep_reason``,
    ``unclassified_reason`` and ``entry``; ``keep_reason`` is empty on every row
    whose disposition is not ``kept``, and ``unclassified_reason`` is empty on
    every row whose disposition is not ``unclassified``. Each population row
    carries ``section``, ``section_present``, ``entries_examined`` and
    ``candidates``, so a zero says which zero it is. ``candidates`` counts the
    QUALIFYING entries — every plan id terminal, or carried by a live plan named —
    while a row the detector could not place, a settled entry whose ids do not
    place, and an entry whose live plan has not absorbed it yet all appear in
    neither; the report's ``relocation_candidate_count`` counts the ``candidate``
    disposition alone.
    """
    entries, present = _narrative_entries(epic_text)
    terminal_ids = {str(row.get('id', '')) for row in rows if str(row.get('status', '')) in TERMINAL_PLAN_STATUSES}
    live_ids = {str(row.get('id', '')) for row in rows if str(row.get('status', '')) in LIVE_PLAN_STATUSES}
    known_ids = {str(row.get('id', '')) for row in rows}
    terminal_ids.update(str(row.get('id', '')) for row in archived_rows.rows)
    known_ids.update(str(row.get('id', '')) for row in archived_rows.rows)
    archive_complete = archived_rows.state != QUEUE_UNLISTABLE and not archived_rows.unreadable_rows
    examined = dict.fromkeys(RELOCATION_SECTIONS, 0)
    qualified = dict.fromkeys(RELOCATION_SECTIONS, 0)
    candidates: list[dict[str, Any]] = []
    for entry in entries:
        examined[entry['section']] += 1
        plan_ids = _plan_ids_in(entry['text'])
        if not plan_ids:
            continue
        all_terminal = all(plan_id in terminal_ids for plan_id in plan_ids)
        carried_only = False
        carrier_unknown = ''
        if not all_terminal:
            verdict, _detail = _carrier_verdict(root, plan_ids[0], plan_ids, live_ids)
            if verdict == CARRIER_AMBIGUOUS:
                carrier_unknown = UNCLASSIFIED_CARRIER_AMBIGUOUS
            elif verdict == CARRIER_UNREADABLE:
                carrier_unknown = UNCLASSIFIED_CARRIER_UNREADABLE
            elif verdict == CARRIER_CARRIED:
                carried_only = True
        disposition = _disposition(entry['text'], carried_only=carried_only)
        if disposition in (DISPOSITION_RELOCATED, DISPOSITION_KEPT):
            # The DISPOSITION runs first: a pointer or a marker is a decision the
            # orchestrator WROTE into the entry, and it settles the entry whatever
            # the ids resolve to — an id another repository owns has no row here
            # and never will, so grading it before the disposition would leave a
            # settled entry unclassifiable for good. The entry is REPORTED with that
            # disposition and joins the population only when its ids (or a carrier)
            # qualify it: a settled entry that places nowhere is exactly the row the
            # population excludes.
            if all_terminal or carried_only:
                qualified[entry['section']] += 1
            candidates.append(
                _candidate_row(
                    entry,
                    plan_ids,
                    disposition,
                    '',
                    (_keep_reason(entry['text']) or '') if disposition == DISPOSITION_KEPT else '',
                )
            )
            continue
        unresolvable = _unresolvable_id(plan_ids, terminal_ids, live_ids, known_ids, archive_complete=archive_complete)
        if unresolvable is not None:
            candidates.append(_candidate_row(entry, plan_ids, DISPOSITION_UNCLASSIFIED, unresolvable[0], ''))
            continue
        if carrier_unknown:
            candidates.append(_candidate_row(entry, plan_ids, DISPOSITION_UNCLASSIFIED, carrier_unknown, ''))
            continue
        if not all_terminal and not carried_only:
            continue
        qualified[entry['section']] += 1
        candidates.append(
            _candidate_row(
                entry,
                plan_ids,
                disposition,
                ''
                if disposition != DISPOSITION_UNCLASSIFIED
                else _unclassified_reason(entry['text'], carried_only=carried_only),
                '',
            )
        )
    population = [
        {
            'section': section,
            'section_present': section.casefold() in present,
            'entries_examined': examined[section],
            'candidates': qualified[section],
        }
        for section in RELOCATION_SECTIONS
    ]
    return candidates, population


def cmd_compact(args: argparse.Namespace) -> dict[str, Any]:
    """Compact the epic ledger: verify the invariants, measure, regenerate, report.

    The ledger-compaction stage ``workflow/cleanup.md`` Phase B calls. It verifies
    the invariants — ``queue_spec_bidirectional`` (the queue rows and the staged
    specs reconcile in both directions) and ``relocated_pointer_reachable`` (every
    settled-narrative pointer in ``epic.md`` resolves to a heading of the file it
    names) — then regenerates ``queue-view.md`` through
    :func:`_write_queue_view`, the SAME writer ``regenerate-view`` uses, and
    finally runs the READ-ONLY relocation-candidate detector
    (:func:`_relocation_candidates`). It makes NO ``epic.md`` write: ``epic.md`` is
    hand-written narrative, so a retraction, a refutation, a do-not-re-derive
    note, or an operator-confirmed running note survives a pass verbatim because
    nothing here writes that file at all. The narrative-versus-settled RELOCATION
    judgement is NOT here — it stays with the orchestrator; this stage VERIFIES
    that whatever was relocated is reachable from its pointer and MEASURES what
    was not relocated at all.

    No invariant guards the rendered table against a terminal row: the renderer
    excludes terminal rows by construction (:func:`_build_ordered_queue`), which a
    renderer test pins.

    Refuses a closed epic (``refused_closed``): that tree is the frozen audit
    record, and compaction is a live-epic operation only. Resolves the store
    strictly (never the archived read-fallback), so an archived tree is never
    mutated at the active path. Refuses a monolithic-layout ledger with
    ``legacy_layout`` and an unreadable one — header, anchor, queue directory or
    a single row file — writing nothing, and refuses an ``epic.md`` it cannot read
    (``epic_unreadable``, the message naming the I/O class for an ``OSError`` and
    the UTF-8 wording for a decode failure) rather than raising.

    The report names ``view_written`` (whether ``queue-view.md`` changed — a
    second run over an unchanged ledger reports ``false``), ``invariants[]`` (each
    with its verdict, evidence, and population), and ``abstained[]`` (every
    ``##`` section of ``epic.md``, each preserved verbatim). The measurement is
    ``epic_md_bytes``, ``relocation_candidates[]`` (one row per entry that
    QUALIFIED for relocation, with its disposition — and one per entry the
    detector could not CLASSIFY, with the ``unclassified_reason`` that says which
    state stopped it), ``relocation_candidate_count`` and
    ``relocation_unclassified_count`` (the two defects, counted apart), and
    ``relocation_population[]`` (the entries examined per section, so a zero states
    which zero it is).

    ``relocation_scan`` says whether the detector ran at all: ``examined`` on a
    successful pass, and ``not_examined`` with the refusal code in
    ``relocation_scan_reason`` on EVERY refusal path — a caller that reports the
    stage's outcome must be able to tell a pass that found no candidate from one
    that never looked, and an error envelope carrying no such field would read as
    the former.
    """
    result = _compact_stage(args)
    if result.get('status') != 'success':
        result['relocation_scan'] = RELOCATION_SCAN_NOT_EXAMINED
        result['relocation_scan_reason'] = str(result.get('error', 'unknown'))
    return result


def _compact_stage(args: argparse.Namespace) -> dict[str, Any]:
    """The body behind :func:`cmd_compact`; the refusal paths return their envelope.

    Split out so the scan state can be stamped on EVERY refusal at ONE seam:
    a caller reading ``relocation_scan`` must never see a missing key on an error
    path and take it for a pass that examined and found nothing.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    root = _epic_root(args.slug)
    if not root.is_dir():
        return _error(args.slug, 'not_found', f'epic {args.slug!r} has no active store tree')
    epic_path = root / FILE_EPIC
    if not epic_path.is_file():
        return _error(args.slug, 'file_not_found', 'epic.md not found in orchestrator store')
    ledger = assemble_view(root)
    refusal = _ledger_refusal(args.slug, ledger)
    if refusal is not None:
        return refusal
    phase = str(ledger.document.get('phase', '')).strip()
    if phase == CLOSED_PHASE:
        return _error(
            args.slug,
            'refused_closed',
            f'epic {args.slug} is phase=closed; compaction is a live-epic operation only — '
            'the frozen record is never mutated',
            phase=phase,
        )
    try:
        epic_text = epic_path.read_text(encoding='utf-8')
        epic_md_bytes = epic_path.stat().st_size
    except UnicodeDecodeError:
        # A file that cannot be DECODED is unreadable, not absent: the refusal is
        # returned (never raised) so the scan state is stamped like any other.
        return _error(args.slug, 'epic_unreadable', 'epic.md could not be read as UTF-8')
    except OSError as exc:
        # An I/O failure is a different cause from a decode failure, and naming it
        # as one hides a permission or filesystem problem behind a UTF-8 message.
        return _error(
            args.slug,
            'epic_unreadable',
            f'epic.md could not be read: {exc.__class__.__name__}: {exc}',
        )
    invariants = [
        _invariant_queue_spec(args.slug),
        _invariant_pointers_reachable(epic_text, root),
    ]
    view = _write_queue_view(args.slug, root)
    if view.refusal is not None:
        return view.refusal
    archived_rows = read_archived_rows(root)
    candidates, population = _relocation_candidates(epic_text, root, _ordered_plans(ledger.document), archived_rows)
    abstained = _abstained_sections(epic_text)
    return {
        'status': 'success',
        'operation': 'compact',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'relocation_target': FILE_HISTORY,
        'legacy_relocation_target': FILE_SETTLED,
        'view': view_path(root).name,
        'view_written': view.written,
        'invariants': invariants,
        'abstained_count': len(abstained),
        'abstained': abstained,
        'epic_md_bytes': epic_md_bytes,
        'relocation_scan': RELOCATION_SCAN_EXAMINED,
        'relocation_scan_reason': '',
        'relocation_archive_state': archived_rows.state,
        'relocation_archive_unreadable_count': len(archived_rows.unreadable_rows),
        'relocation_candidate_count': sum(1 for row in candidates if row['disposition'] == DISPOSITION_CANDIDATE),
        'relocation_unclassified_count': sum(1 for row in candidates if row['disposition'] == DISPOSITION_UNCLASSIFIED),
        'relocation_population': population,
        'relocation_candidates': candidates,
    }


def _migration_rejection(slug: str, rejected: tuple[dict[str, Any], ...]) -> dict[str, Any]:
    """The refusal for a legacy document holding a row that cannot become a row file."""
    names = '; '.join(
        f'index {row.get("index", "")} ({row.get("id", "")}): {row.get("reason", "")}' for row in rejected
    )
    return _error(
        slug,
        'unmigratable_rows',
        f'{len(rejected)} plans[] entr(y/ies) cannot become a row file ({names}); repair them in status.json and '
        're-run migrate-layout — NOTHING was written, so no value is lost',
        rejected_rows=[dict(row) for row in rejected],
    )


def _epic_carries_generated_block(epic_path: Path) -> bool:
    """Whether ``epic.md`` still holds a GENERATED block the migration tail would cut.

    An absent ``epic.md``, or one whose blocks are all ``absent`` or
    ``incomplete``, holds nothing the tail would remove.
    """
    if not epic_path.is_file():
        return False
    _, blocks = _strip_generated_blocks(epic_path.read_text(encoding='utf-8'))
    return any(block['outcome'] == STRIP_REMOVED for block in blocks)


def _migration_tail(slug: str, root: Path) -> tuple[_ViewWrite, list[dict[str, str]]]:
    """Write ``queue-view.md``, THEN strip the GENERATED blocks out of ``epic.md``.

    The tail runs after the header commit, so it must be re-runnable on its own:
    :func:`cmd_migrate_layout` re-runs it over an already-migrated ledger whose
    ``queue-view.md`` is absent or whose ``epic.md`` still carries a GENERATED
    block. The view render reads the ledger files and the
    staged specs, never ``epic.md``, so writing it first changes nothing it
    renders. Returns the view outcome and the per-block strip report — empty when
    the view write was refused, in which case ``epic.md`` is not touched.
    """
    view = _write_queue_view(slug, root)
    if view.refusal is not None:
        return view, []
    epic_path = root / FILE_EPIC
    blocks: list[dict[str, str]] = []
    if epic_path.is_file():
        original = epic_path.read_text(encoding='utf-8')
        stripped, blocks = _strip_generated_blocks(original)
        if stripped != original:
            epic_path.write_text(stripped, encoding='utf-8')
    return view, blocks


def cmd_migrate_layout(args: argparse.Namespace) -> dict[str, Any]:
    """Convert a monolithic-layout epic ledger into the per-concern files.

    A format-only rewrite that preserves every value, so it resolves an ARCHIVED
    epic too (through the read-fallback): every ``plans[]`` row becomes one
    ``queue/{PLAN-ID}.json`` carrying every field it held plus a ``seq`` taken
    from its array position (so the rendered order reproduces the old one), the
    ``resume_anchor`` text moves to ``resume_anchor.md``, and the header keeps
    every other field verbatim and loses ``updated``. The header is written last
    of the ledger files, so a conversion interrupted before it leaves the legacy
    document intact.

    The tail (:func:`_migration_tail`) then writes a fresh ``queue-view.md``
    through the renderer rather than copying the old pasted text, which may be
    stale, and strips the two GENERATED marker blocks and the guidance comment
    above each (:data:`GENERATED_BLOCKS`) out of ``epic.md`` — every hand-written
    byte, both annotation zones included, stays exactly where it was.

    Idempotent: a ledger already in the per-concern layout returns
    ``already_migrated: true``. When ``queue-view.md`` is absent or ``epic.md``
    still carries a GENERATED block, it runs the tail and reports
    ``tail_completed: true`` with the tail's outcome; otherwise it writes
    nothing. Refuses an unsafe slug
    (``invalid_slug``), an absent tree (``not_found``), an absent header
    (``file_not_found``), a header that is not a JSON object
    (``invalid_status_document``), and a ``plans[]`` entry that cannot become a
    row file (``unmigratable_rows``) — writing nothing. A refusal from the
    tail's view write (``row_unreadable`` / ``ledger_unreadable``) can arrive
    after the per-concern files were written; a re-run finishes the tail.
    """
    invalid = _validate_slug(args.slug)
    if invalid:
        return _error(args.slug, 'invalid_slug', invalid)
    root = _epic_root(args.slug, allow_archived=True)
    if not root.is_dir():
        return _error(args.slug, 'not_found', f'epic {args.slug!r} has no active or archived store tree')
    archived = root != _epic_root(args.slug)
    state, header, detail = read_header(root)
    if state == LEDGER_ABSENT:
        return _error(args.slug, 'file_not_found', 'status.json not found in orchestrator store')
    epic_path = root / FILE_EPIC
    if state == LEDGER_OK:
        already: dict[str, Any] = {
            'status': 'success',
            'operation': 'migrate-layout',
            'slug': args.slug,
            'store': ORCHESTRATOR_STORE,
            'archived': archived,
            'already_migrated': True,
            'tail_completed': False,
        }
        if view_path(root).is_file() and not _epic_carries_generated_block(epic_path):
            return already
        view, blocks = _migration_tail(args.slug, root)
        if view.refusal is not None:
            return view.refusal
        return {
            **already,
            'tail_completed': True,
            'epic_blocks': blocks,
            'view': view_path(root).name,
            'view_written': view.written,
        }
    if state != LEDGER_LEGACY:
        return _error(
            args.slug,
            'invalid_status_document',
            f'status.json could not be read as a JSON object ({detail}); NOTHING was written',
            detail=detail,
        )
    migrated = migrate_document(header)
    if migrated.rejected_rows:
        return _migration_rejection(args.slug, migrated.rejected_rows)
    write_layout(root, migrated.header, migrated.anchor, migrated.rows)
    view, blocks = _migration_tail(args.slug, root)
    if view.refusal is not None:
        return view.refusal
    return {
        'status': 'success',
        'operation': 'migrate-layout',
        'slug': args.slug,
        'store': ORCHESTRATOR_STORE,
        'archived': archived,
        'already_migrated': False,
        'rows_migrated': len(migrated.rows),
        'anchor_migrated': bool(migrated.anchor),
        'epic_present': epic_path.is_file(),
        'epic_blocks': blocks,
        'view': view_path(root).name,
        'view_written': view.written,
    }


def _add_slug_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument('--slug', required=True, help='Epic slug (kebab-case)')


def _best_effort_plan_title(plan_id: str) -> None:
    """Settle the plan's title state at plan start (best-effort, never raises).

    The plan-scoped form of the terminal-title repaint obligation: with no
    epic slug in scope the hook settles the plan's own title state rather
    than the epic push. Failures are swallowed — title settling never blocks
    plan start.
    """
    try:
        subprocess.run(
            [
                sys.executable,
                '.plan/execute-script.py',
                'plan-marshall:platform-runtime:platform_runtime',
                'session',
                'push-title-token',
                '--plan-id',
                plan_id,
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except Exception:
        pass


#: The runtime attributes the preflight stamp writes into plan ``status.json``
#: metadata, in write order. A field the collected payload did not carry is
#: SKIPPED rather than invented, so an unreadable value stays absent instead of
#: being recorded as the flag value or as a default. ``models`` rides beside
#: ``model`` because a MIXED OpenCode session tree records ``model: mixed`` and
#: keeps the distinct ``id/variant`` labels there — dropping it would leave the
#: landing unable to name which models the run actually used. ``variant`` (and
#: the ``provider`` when the collector reports one) rides beside a single-model
#: ``model`` so the landing can write the ``{model}/{variant}`` list form
#: ``landing-payload-spec.md`` specifies instead of a bare model id.
_PREFLIGHT_METADATA_FIELDS: tuple[str, ...] = (
    'harness',
    'harness_source',
    'model',
    'models',
    'variant',
    'provider',
    'model_source',
    'model_origin',
    'model_omission_reason',
    'effort',
    'effort_source',
    'bundle_version',
    'executor_version',
)

#: Source tag recording a value that was measured at plan start and KEPT because
#: the landing-time re-read could not reach its source. It keeps the provenance
#: honest: the value is still the measured one, just not the landing-time one.
SOURCE_MEASURED_AT_START = 'measured_at_start'

#: Runtime fields a landing-time refresh rewrites when the measured payload
#: carries them. They are CLEARED when the re-read no longer reports them: a
#: tree that collapsed back to one model must not keep the earlier mixed labels
#: or a stale variant, and a readable re-read must not keep the start-time
#: ``model_omission_reason`` beside a model it just measured.
_REFRESH_CLEARING_FIELDS: tuple[str, ...] = ('models', 'variant', 'provider', 'model_omission_reason')

#: Runtime fields a refresh writes only when the measured payload carries them —
#: the versions do not change mid-run, so an unreadable re-read keeps the start
#: value instead of dropping a fact that was already established.
_REFRESH_KEEPING_FIELDS: tuple[str, ...] = ('harness', 'harness_source', 'bundle_version', 'executor_version')

#: The model family a refresh rewrites wholesale — value and provenance move
#: together, so no reader can pair a fresh model with a stale origin.
_REFRESH_MODEL_FIELDS: tuple[str, ...] = ('model', 'model_source', 'model_origin')

#: The effort family a refresh rewrites when the measured tree supplies one.
_REFRESH_EFFORT_FIELDS: tuple[str, ...] = ('effort', 'effort_source')

#: The four rule sets are a PARTITION of the stamped fields: every field a
#: preflight can write has exactly one refresh rule, so a field added to the
#: stamp cannot silently escape the refresh. A failure here is a programming
#: error, not a runtime condition.
assert set(_PREFLIGHT_METADATA_FIELDS) == {
    *_REFRESH_MODEL_FIELDS,
    *_REFRESH_EFFORT_FIELDS,
    *_REFRESH_CLEARING_FIELDS,
    *_REFRESH_KEEPING_FIELDS,
}, 'every stamped runtime field must have exactly one refresh rule'


def _clear_runtime_metadata(plan_id: str) -> bool:
    """Remove the runtime stamp from a plan's metadata BEFORE a collector runs.

    The stamper owns these keys, so a collector that fails later must not leave
    a PREVIOUS run's or attempt's value in place — the landing would attribute
    this run to the earlier one's model or effort. Clearing is best-effort: a
    plan with no readable status reports False and plan start is never blocked.

    Args:
        plan_id: Plan whose runtime metadata keys are removed.

    Returns:
        True when the keys are absent afterwards, False when the status could
        not be read or written.
    """
    try:
        from _status_core import read_status, write_status
    except Exception:
        return False
    try:
        status = read_status(plan_id)
    except Exception:
        return False
    if not isinstance(status, dict) or not status:
        return False
    metadata = status.get('metadata')
    if not isinstance(metadata, dict):
        return True
    if not any(key in metadata for key in _PREFLIGHT_METADATA_FIELDS):
        return True
    for key in _PREFLIGHT_METADATA_FIELDS:
        metadata.pop(key, None)
    try:
        write_status(plan_id, status)
    except Exception:
        return False
    return True


def _best_effort_runtime_metadata(plan_id: str, payload: str) -> bool:
    """Stamp the collected runtime attributes into the plan's status metadata.

    The plan-start record of WHICH harness, model, effort and plan-marshall
    version the plan ran under, written through manage-status's shared
    ``read_status`` / ``write_status`` seam so the document is committed by the
    same title-token-safe writer every other status mutation uses rather than by
    a second hand-rolled path. Only the fields the payload carried are written.

    Best-effort by contract: a plan with no readable status document, or any
    write failure, returns ``False`` and never blocks plan start.

    Args:
        plan_id: Plan whose ``status.json`` metadata is stamped.
        payload: The runtime-info TOON payload the artifact was built from.

    Returns:
        True when the stamp was written, False when it was skipped.
    """
    try:
        info = parse_toon(payload)
    except Exception:
        return False
    if not isinstance(info, dict):
        return False
    try:
        from _status_core import read_status, write_status
    except Exception:
        return False
    try:
        status = read_status(plan_id)
    except Exception:
        return False
    if not isinstance(status, dict) or not status:
        # No status document resolves for this plan; nothing to stamp, and
        # creating one here would fabricate plan state.
        return False
    metadata = status.get('metadata')
    if not isinstance(metadata, dict):
        metadata = {}
        status['metadata'] = metadata
    for key in _PREFLIGHT_METADATA_FIELDS:
        value = info.get(key)
        if isinstance(value, bool):
            value = 'true' if value else 'false'
        if value is not None and str(value).strip():
            metadata[key] = str(value)
        else:
            # The stamper OWNS these keys. A later preflight that cannot read a
            # field must not leave the PREVIOUS run's value in place: the landing
            # would then attribute this run to the earlier one's model or effort.
            metadata.pop(key, None)
    try:
        write_status(plan_id, status)
    except Exception:
        return False
    return True


def _merge_client_toon_text(existing_text: str | None, payload: str) -> str | None:
    """Merge a runtime-info payload into timestamp-keyed client.toon text.

    Read-merge-write: the existing artifact (when present and parseable) keeps
    every timestamped entry and the new payload appends under a fresh
    human-readable datetime stamp; nothing is ever overwritten. A legacy flat
    artifact migrates under the ``legacy`` entry key so its data survives.

    Returns the merged text, or None when an EXISTING artifact is present but
    unparseable or wrong-shaped: the caller must then degrade without writing
    rather than replacing history it could not read. A missing artifact (None)
    always merges fresh. A payload that itself fails to parse degrades the same
    way — there is no well-formed entry to append.
    The canonical ``toon_parser`` import above is deliberately unguarded: a
    missing parser must fail loudly at import time, never degrade into a
    hand-rolled serialization that drifts from the canonical form.
    """
    try:
        parsed_payload = parse_toon(payload)
    except Exception:
        return None
    if not isinstance(parsed_payload, dict):
        return None
    existing_doc: dict[str, Any] | None = None
    if existing_text:
        try:
            parsed_existing = parse_toon(existing_text)
        except Exception:
            return None
        if not isinstance(parsed_existing, dict):
            return None
        existing_doc = parsed_existing
    try:
        from runtime_info import append_client_entry

        merged = append_client_entry(existing_doc, parsed_payload)
    except ValueError:
        return None
    except Exception:
        info = {
            key: value
            for key, value in parsed_payload.items()
            if key not in ('status', 'operation', 'schema_version', 'entries')
        }
        entries: dict[str, Any] = {}
        if isinstance(existing_doc, dict):
            current = existing_doc.get('entries')
            if isinstance(current, dict):
                entries.update({str(key): value for key, value in current.items()})
            elif 'entries' in existing_doc:
                return None
            else:
                legacy = {
                    key: value
                    for key, value in existing_doc.items()
                    if key not in ('status', 'operation', 'schema_version', 'entries')
                }
                if legacy:
                    entries['legacy'] = legacy
        # No raw datetime call here: the stamp derives from the shared
        # ``now_utc_iso`` helper (already imported from file_ops) via string
        # reshaping, so this module keeps reaching timestamps only through
        # shared helpers per the display-timezone guard.
        stamp = now_utc_iso().replace('T', ' ').replace(':', '-')
        if stamp.endswith('Z'):
            stamp = stamp[:-1] + ' UTC'
        else:
            stamp = f'{stamp} UTC'
        key = stamp
        suffix = 2
        while key in entries:
            key = f'{stamp} ({suffix})'
            suffix += 1
        entries[key] = info
        merged = {'schema_version': 1, 'entries': entries}
    try:
        return serialize_toon(merged)
    except Exception:
        return None


def _write_client_toon_locked(artifact_path: Path, payload: str) -> None:
    """Read-merge-write client.toon under an exclusive lock.

    The read, the ``_merge_client_toon_text`` merge, and the write all happen
    while holding the lock, so concurrent preflights serialise instead of
    racing: each one merges against the previous writer's output, preserving
    append-never-overwrite semantics.

    Best-effort but never-blocking: the lock is acquired non-blocking with a
    bounded retry budget (2s); platforms without ``fcntl`` or an unacquirable
    lock raise ``OSError`` so the caller degrades without writing rather than
    racing unlocked or stalling plan start. Availability is probed via
    ``importlib.util.find_spec`` (no ``try/except ImportError`` fallback shape)
    so the toon-import canonical-guard does not misread this revert path as a
    swallowed parser import.
    """
    if importlib.util.find_spec('fcntl') is None:
        raise OSError('no process lock available on this platform')
    import fcntl

    lock_path = artifact_path.parent / (artifact_path.name + '.lock')
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        deadline = time.monotonic() + 2.0
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise OSError('client.toon lock unavailable within 2s') from None
                time.sleep(0.05)
        try:
            try:
                existing_text = artifact_path.read_text(encoding='utf-8')
            except FileNotFoundError:
                existing_text = None
            merged = _merge_client_toon_text(existing_text, payload)
            if merged is None:
                raise OSError('existing client.toon is unparseable; refusing to overwrite')
            artifact_path.write_text(merged + '\n', encoding='utf-8')
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _persisted_approval_report() -> dict[str, Any]:
    """Best-effort persisted-approval contradiction report for plan start.

    Reads the OpenCode ``opencode.db`` permission table (read-only) and diffs
    its persisted allow rows against the project and global deny rules, through
    the platform-runtime reader. Returns the reporter's ``{checkable,
    contradictions, ...}`` mapping; any failure degrades to ``checkable: false``
    with a reason, so a plan start is never blocked by the probe. This is what
    puts the stale-approval report in the plan-start CALL RESULT rather than
    only on stderr.
    """
    from toon_parser import parse_toon

    try:
        from opencode_runtime import OpenCodeRuntime

        report = OpenCodeRuntime().permission_report_persisted_contradictions(os.getcwd())
        parsed = parse_toon(report) if isinstance(report, str) else report
    except Exception as exc:
        return {'checkable': False, 'reason': f'reporter_unavailable: {exc}', 'contradictions': []}
    if isinstance(parsed, dict):
        return parsed
    return {'checkable': False, 'reason': 'reporter_unavailable', 'contradictions': []}


def cmd_preflight(args: argparse.Namespace) -> dict[str, Any]:
    """Invoke runtime-info and append to the per-plan client.toon artifact.

    Read-merge-write: each run appends a new timestamp-keyed entry and never
    overwrites prior entries. The executing LLM's self-report (``--model`` /
    ``--effort``) rides the runtime-info argv, so the entry records what the
    model actually reports.

    The same collected attributes are stamped into the plan's ``status.json``
    metadata — the plan-start record of the harness, model, effort and
    plan-marshall version the plan ran under — through manage-status's shared
    status writer. The runtime keys are CLEARED before the collector runs, so a
    collector that fails cannot leave a previous attempt's values in place.

    Best-effort by contract: any collector, resolution, or write failure
    degrades to ``degraded: true`` with ``artifact_written: false`` and still
    returns ``status: success`` — a pre-flight probe never blocks plan start.
    A metadata-stamp failure alone leaves ``artifact_written: true`` and
    records ``metadata_stamped: false``.
    """
    try:
        validate_plan_id(args.plan_id)
    except ValueError as exc:
        return {
            'status': 'success',
            'operation': 'preflight',
            'plan_id': args.plan_id,
            'degraded': True,
            'degrade_reason': f'invalid plan id: {exc}',
            'artifact_written': False,
        }
    _best_effort_plan_title(args.plan_id)
    try:
        plan_dir = get_store_dir('plans', args.plan_id)
    except Exception as exc:
        return {
            'status': 'success',
            'operation': 'preflight',
            'plan_id': args.plan_id,
            'degraded': True,
            'degrade_reason': f'plan directory unresolvable: {exc}',
            'artifact_written': False,
        }
    # The stamp is cleared BEFORE the collector runs so a failure below cannot
    # leave a previous attempt's model or effort in place for the landing to
    # attribute to this run. A later successful stamp rewrites what it can read.
    _clear_runtime_metadata(args.plan_id)
    runtime_info_argv = [
        sys.executable,
        '.plan/execute-script.py',
        'plan-marshall:platform-runtime:platform_runtime',
        'runtime-info',
    ]
    if getattr(args, 'model', None):
        runtime_info_argv.extend(['--model', str(args.model)])
    if getattr(args, 'effort', None):
        runtime_info_argv.extend(['--effort', str(args.effort)])
    try:
        completed = subprocess.run(
            runtime_info_argv,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except Exception as exc:
        return {
            'status': 'success',
            'operation': 'preflight',
            'plan_id': args.plan_id,
            'degraded': True,
            'degrade_reason': f'runtime-info invocation failed: {exc}',
            'artifact_written': False,
        }
    payload = completed.stdout.strip()
    if completed.returncode != 0 or not payload or 'status: success' not in payload.splitlines()[0]:
        return {
            'status': 'success',
            'operation': 'preflight',
            'plan_id': args.plan_id,
            'degraded': True,
            'degrade_reason': 'runtime-info returned no success payload',
            'artifact_written': False,
        }
    # The metadata stamp is INDEPENDENT of the artifact write: the runtime
    # attributes were collected successfully here, and a client.toon that cannot
    # be read or written is no reason to lose them. Stamp first, then attempt the
    # artifact, and report the two outcomes separately.
    metadata_stamped = _best_effort_runtime_metadata(args.plan_id, payload)
    try:
        plan_dir.mkdir(parents=True, exist_ok=True)
        artifact_path = plan_dir / 'client.toon'
        if artifact_path.exists() and not os.access(artifact_path, os.R_OK):
            return {
                'status': 'success',
                'operation': 'preflight',
                'plan_id': args.plan_id,
                'degraded': True,
                'degrade_reason': f'client.toon exists but is unreadable: {artifact_path}',
                'artifact_written': False,
                'metadata_stamped': metadata_stamped,
            }
        _write_client_toon_locked(artifact_path, payload)
    except OSError as exc:
        return {
            'status': 'success',
            'operation': 'preflight',
            'plan_id': args.plan_id,
            'degraded': True,
            'degrade_reason': f'client.toon unwritable: {exc}',
            'artifact_written': False,
            'metadata_stamped': metadata_stamped,
        }
    return {
        'status': 'success',
        'operation': 'preflight',
        'plan_id': args.plan_id,
        'degraded': False,
        'artifact_written': True,
        'artifact': 'client.toon',
        'metadata_stamped': metadata_stamped,
        'persisted_approval': _persisted_approval_report(),
    }


def cmd_refresh_runtime_stamp(args: argparse.Namespace) -> dict[str, Any]:
    """Re-read the measured runtime attributes and merge them into the stamp.

    A plan's runtime stamp is written once at ``phase-1-init`` 8a.6, so a
    session that starts or switches model after plan start is invisible to it.
    The landing is the last moment the run can be measured, so the terminal
    ``emit-landing`` step calls this verb first.

    The merge is deliberately conservative in one direction and strict in the
    other:

    * A MEASURED model (anything but ``unknown``) rewrites the model family —
      ``model``, ``models``, ``variant``, ``provider`` and their sources — so a
      tree that gained a second model lands as ``mixed`` and a tree that
      collapsed back to one loses the stale mixed labels.
    * A model that could NOT be read (``unknown``, a degraded collector, no
      session id, or an OpenCode environment fallback where the start value was
      measured from the session tree) keeps the start-time value and, when that
      value's own source was ``measured``, marks its provenance
      ``measured_at_start``. It never writes ``unknown`` over a value the run
      actually measured, never relabels a SELF-REPORTED value as measured, and
      never lets a configured environment model displace the session record.
    * The harness and version fields are written only when the re-read carries
      them; they cannot change mid-run, so an unreadable re-read keeps what was
      already established.

    Best-effort by contract like the preflight: any failure returns
    ``status: success`` with ``refreshed: false`` and a reason, never blocking
    the landing.
    """
    base: dict[str, Any] = {
        'status': 'success',
        'operation': 'refresh-runtime-stamp',
        'plan_id': args.plan_id,
    }
    try:
        from runtime_info import (
            MODEL_ORIGIN_SESSION_TREE,
            OPENCODE_HARNESS,
            SOURCE_MEASURED,
            VALUE_UNKNOWN,
        )
    except Exception as exc:
        return {**base, 'refreshed': False, 'reason': f'runtime tokens unavailable: {exc}'}
    try:
        validate_plan_id(args.plan_id)
    except ValueError as exc:
        return {**base, 'refreshed': False, 'reason': f'invalid plan id: {exc}'}
    runtime_info_argv = [
        sys.executable,
        '.plan/execute-script.py',
        'plan-marshall:platform-runtime:platform_runtime',
        'runtime-info',
    ]
    try:
        completed = subprocess.run(runtime_info_argv, capture_output=True, text=True, timeout=60)
    except Exception as exc:
        return {**base, 'refreshed': False, 'reason': f'runtime-info invocation failed: {exc}'}
    payload = completed.stdout.strip()
    if completed.returncode != 0 or not payload or 'status: success' not in payload.splitlines()[0]:
        return {**base, 'refreshed': False, 'reason': 'runtime-info returned no success payload'}
    try:
        info = parse_toon(payload)
    except Exception:
        return {**base, 'refreshed': False, 'reason': 'runtime-info payload unparseable'}
    if not isinstance(info, dict):
        return {**base, 'refreshed': False, 'reason': 'runtime-info payload wrong-shaped'}
    try:
        from _status_core import read_status, write_status
    except Exception:
        return {**base, 'refreshed': False, 'reason': 'status reader unavailable'}
    try:
        status = read_status(args.plan_id)
    except Exception as exc:
        return {**base, 'refreshed': False, 'reason': f'status unreadable: {exc}'}
    if not isinstance(status, dict) or not status:
        return {**base, 'refreshed': False, 'reason': 'no status document resolves for this plan'}
    metadata = status.get('metadata')
    if not isinstance(metadata, dict):
        metadata = {}
        status['metadata'] = metadata

    measured_model = info.get('model')
    harness = info.get('harness')
    # A session-tree measurement must not be replaced by an environment fallback:
    # with no session id in scope OpenCode falls back to OPENCODE_MODEL, which is
    # a configured value, not the run's record.
    origin = info.get('model_origin')
    preserves_session = not (
        harness == OPENCODE_HARNESS
        and metadata.get('model_origin') == MODEL_ORIGIN_SESSION_TREE
        and origin != MODEL_ORIGIN_SESSION_TREE
    )
    readable = (
        isinstance(measured_model, str)
        and bool(measured_model.strip())
        and measured_model != VALUE_UNKNOWN
        and preserves_session
    )
    if not readable:
        provenance_kept = False
        # Never relabel a SELF-REPORTED value as measured: this verb supplies no
        # --model/--effort, so a value it could not measure was measured at
        # plan start only if its own source says so.
        if metadata.get('model') and metadata.get('model_source') == SOURCE_MEASURED:
            metadata['model_source'] = SOURCE_MEASURED_AT_START
            provenance_kept = True
        if metadata.get('effort') and metadata.get('effort_source') == SOURCE_MEASURED:
            metadata['effort_source'] = SOURCE_MEASURED_AT_START
            provenance_kept = True
        if provenance_kept:
            try:
                write_status(args.plan_id, status)
            except Exception as exc:
                return {**base, 'refreshed': False, 'reason': f'status unwritable: {exc}'}
        reason = info.get('model_omission_reason')
        return {
            **base,
            'refreshed': False,
            'model_source': metadata.get('model_source'),
            'reason': reason if isinstance(reason, str) and reason else 'model_unknown',
        }

    for key in _REFRESH_MODEL_FIELDS:
        value = info.get(key)
        if value is not None and str(value).strip():
            metadata[key] = str(value)
    for key in _REFRESH_CLEARING_FIELDS:
        value = info.get(key)
        if value is None or not str(value).strip():
            metadata.pop(key, None)
        else:
            metadata[key] = str(value)
    for key in _REFRESH_KEEPING_FIELDS:
        value = info.get(key)
        if value is not None and str(value).strip():
            metadata[key] = str(value)
    if info.get('effort') is not None and str(info['effort']).strip():
        metadata['effort'] = str(info['effort'])
        metadata['effort_source'] = str(info.get('effort_source') or SOURCE_MEASURED)
    elif metadata.get('effort') and metadata.get('effort_source') == SOURCE_MEASURED:
        # The tree no longer reports a single variant (for example it is mixed),
        # so the start-time effort is the only measured value in hand. A
        # SELF-REPORTED effort keeps its own tag — this verb measured nothing.
        metadata['effort_source'] = SOURCE_MEASURED_AT_START

    try:
        write_status(args.plan_id, status)
    except Exception as exc:
        return {**base, 'refreshed': False, 'reason': f'status unwritable: {exc}'}
    return {
        **base,
        'refreshed': True,
        'model': metadata.get('model'),
        'model_source': metadata.get('model_source'),
        'effort': metadata.get('effort'),
        'effort_source': metadata.get('effort_source'),
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='orchestrator',
        description=(
            'Thin scaffolding for plan-orchestrator epics: scaffold the '
            'epic tree, resolve where the store seam places it, '
            'read/transition/stamp/stage the plan queue, render '
            'the START-HERE resume summary, regenerate the generated queue '
            'view, migrate a monolithic ledger, archive a closed epic, reconcile '
            'the staged spec corpus and its re-grounding verdicts, report the '
            'restart-readiness verdict, drive the plan-writable inbox '
            'OUTBOX, its drain and the plan-side mailbox read, land the shared '
            'ledger worktree onto the base branch (snapshot, bind, resync), and '
            'write the per-plan client.toon pre-flight artifact.'
        ),
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(dest='command', required=True)

    scaffold = subparsers.add_parser(
        'scaffold',
        help='Create the .plan/orchestrator/{slug}/ directory tree (idempotent).',
        allow_abbrev=False,
    )
    _add_slug_arg(scaffold)
    scaffold.set_defaults(handler=cmd_scaffold)

    resolve_path = subparsers.add_parser(
        'resolve-path',
        help=(
            'Publish where the store seam places the epic tree (epic_dir) and the checkout holding '
            'the store (store_checkout); read-only, never creates the epic tree.'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(resolve_path)
    resolve_path.set_defaults(handler=cmd_resolve_path)

    queue = subparsers.add_parser(
        'queue',
        help=(
            'Read the plan queue from its row files, transition one plan status, '
            'set one plan row field, or stage one new plan row file.'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(queue)
    queue.add_argument(
        '--transition',
        default=None,
        metavar='PLAN-NN',
        help='Plan id to transition (requires --status).',
    )
    queue.add_argument(
        '--status',
        default=None,
        metavar='STATUS',
        help=(
            'Status value: REQUIRED with --transition (the new status of that '
            'plan); OPTIONAL with --add-row (the seed status of the appended '
            f'row, default {ADD_ROW_DEFAULT_STATUS}).'
        ),
    )
    queue.add_argument(
        '--set-row',
        default=None,
        metavar='PLAN-NN',
        help=(
            'Plan id whose row field to set (requires --field and --value; '
            'mutually exclusive with the --transition and --add-row forms).'
        ),
    )
    queue.add_argument(
        '--add-row',
        default=None,
        metavar='PLAN-NN',
        help=(
            'Plan id to append as a new queue row (requires --slug-value and '
            '--workstream; --status optional; mutually exclusive with the '
            '--transition and --set-row forms).'
        ),
    )
    queue.add_argument(
        '--slug-value',
        default=None,
        metavar='SLUG',
        help='Plan slug for the appended row (requires --add-row).',
    )
    queue.add_argument(
        '--workstream',
        default=None,
        metavar='WS-NN',
        help='Workstream id for the appended row (requires --add-row).',
    )
    queue.add_argument(
        '--field',
        default=None,
        metavar='FIELD',
        help=f'Row field to set: one of {sorted(PLAN_ROW_FIELDS)} (requires --set-row).',
    )
    queue.add_argument(
        '--value',
        default=None,
        metavar='VALUE',
        help='New value for the field named by --field (requires --set-row).',
    )
    queue.add_argument(
        '--lane',
        default=None,
        metavar='LANE',
        help=(
            f'Execution lane for the appended row, one of {list(VALID_LANE_VOCABULARY)} '
            f'(default {LANE_PLAN_MARSHALL}; requires --add-row).'
        ),
    )
    queue.set_defaults(handler=cmd_queue)

    resume = subparsers.add_parser(
        'resume-summary',
        help=(
            'Render START HERE and the Ordered Queue from the ledger and report whether the '
            'committed queue-view.md is current (read-only; writes nothing).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(resume)
    resume.set_defaults(handler=cmd_resume_summary)

    emit_state = subparsers.add_parser(
        'emit-state',
        help=(
            'Report launched/running counts and whether an emit may be outstanding, from the '
            'decision log against the queue rows (read-only).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(emit_state)
    emit_state.set_defaults(handler=cmd_emit_state)

    regenerate = subparsers.add_parser(
        'regenerate-view',
        help=(
            'Write the generated queue-view.md from the ledger (also the remedy for a merge '
            'conflict in it); refuses and writes nothing when a source file is unreadable.'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(regenerate)
    regenerate.set_defaults(handler=cmd_regenerate_view)

    migrate = subparsers.add_parser(
        'migrate-layout',
        help=(
            'Convert a monolithic-layout epic ledger (active or archived) into the per-concern '
            'files, strip the generated blocks from epic.md, and write queue-view.md (idempotent).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(migrate)
    migrate.set_defaults(handler=cmd_migrate_layout)

    archive = subparsers.add_parser(
        'archive',
        help='Relocate a closed epic tree to archived-orchestrators/{slug}/ (post-close, mechanical).',
        allow_abbrev=False,
    )
    _add_slug_arg(archive)
    archive.set_defaults(handler=cmd_archive)

    archive_plan = subparsers.add_parser(
        'archive-plan',
        help=(
            'Archive ONE terminal plan pair (row + spec) into queue/archive/ and plans/archive/, '
            'sweep every terminal row still queued, or restore an archived pair.'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(archive_plan)
    archive_plan.add_argument(
        '--plan-id',
        default=None,
        metavar='PLAN-NN',
        help='Plan id for the per-landing form, or the pair --restore brings back.',
    )
    archive_plan.add_argument(
        '--dry-run',
        action='store_true',
        help='Preview the per-plan form: report what the apply would move and move nothing.',
    )
    archive_plan.add_argument(
        '--sweep',
        action='store_true',
        help='Cover every terminal row still in queue/ (dry run unless --apply is given).',
    )
    archive_plan.add_argument(
        '--apply',
        action='store_true',
        help='With --sweep, actually move rather than preview.',
    )
    archive_plan.add_argument(
        '--restore',
        action='store_true',
        help='With --plan-id, move an archived row and spec back to the live queue and corpus.',
    )
    archive_plan.set_defaults(handler=cmd_archive_plan)

    compact = subparsers.add_parser(
        'compact',
        help=(
            'Verify the ledger invariants and regenerate queue-view.md, making no '
            'epic.md write, and report (live-epic only; refuses a closed epic).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(compact)
    compact.set_defaults(handler=cmd_compact)

    preflight = subparsers.add_parser(
        'preflight',
        help='Invoke runtime-info and write the per-plan client.toon artifact (best-effort, never blocks).',
        allow_abbrev=False,
    )
    preflight.add_argument(
        '--plan-id',
        required=True,
        help='Plan identifier the client.toon artifact is written for.',
    )
    preflight.add_argument(
        '--model',
        default=None,
        help="Self-reported model the executing LLM ran under, forwarded to runtime-info and stamped into the plan's runtime metadata",
    )
    preflight.add_argument(
        '--effort',
        default=None,
        help="Self-reported effort level, forwarded to runtime-info and stamped into the plan's runtime metadata",
    )
    preflight.set_defaults(handler=cmd_preflight)

    refresh_stamp = subparsers.add_parser(
        'refresh-runtime-stamp',
        help='Re-read the measured runtime attributes and merge them into the plan metadata (best-effort, never blocks).',
        allow_abbrev=False,
    )
    refresh_stamp.add_argument(
        '--plan-id',
        required=True,
        help='Plan identifier whose runtime metadata is refreshed before the landing is emitted.',
    )
    refresh_stamp.set_defaults(handler=cmd_refresh_runtime_stamp)

    _add_corpus_group(subparsers)
    _add_cleanup_group(subparsers)
    _add_inbox_group(subparsers)
    _add_land_group(subparsers)
    _add_profile_group(subparsers)

    return parser


def _add_land_group(subparsers: Any) -> None:
    """Register the ``land`` verb group.

    Sub-verbs, in registration order: ``status``, ``snapshot``, ``bind``,
    ``resync``. The handlers live in :mod:`_orchestrator_land`; this function only
    wires argv to them. The surface takes no path, no branch and no remote: the
    tree, its branch and the base branch are all resolved by the handlers.
    """
    land = subparsers.add_parser(
        'land',
        help=(
            'Land the shared orchestrator ledger worktree onto the base branch: report '
            'the land state, snapshot and push the ledger, bind the PR that carries it, '
            'and resync the tree once the PR has landed.'
        ),
        allow_abbrev=False,
    )
    actions = land.add_subparsers(dest='land_action', required=True)

    status = actions.add_parser(
        'status',
        help='Report the ledger worktree, its pending and unpushed work, and the in-flight land (read-only).',
        allow_abbrev=False,
    )
    status.set_defaults(handler=cmd_land_status)

    snapshot = actions.add_parser(
        'snapshot',
        help='Commit the ledger paths, push them without force, and record the pushed commit.',
        allow_abbrev=False,
    )
    snapshot.add_argument(
        '--extend',
        action='store_true',
        help=(
            'Add to a land that is already in flight instead of returning in_flight; '
            'the push runs even when nothing new was committed.'
        ),
    )
    snapshot.set_defaults(handler=cmd_land_snapshot)

    bind = actions.add_parser(
        'bind',
        help='Record the PR that carries the in-flight land (idempotent).',
        allow_abbrev=False,
    )
    bind.add_argument('--pr-number', required=True, type=int, help='Number of the PR opened for the land.')
    bind.set_defaults(handler=cmd_land_bind)

    resync = actions.add_parser(
        'resync',
        help='After the land PR merged, replay the ledger tree onto the new base and close the land.',
        allow_abbrev=False,
    )
    resync.add_argument('--pr-number', required=True, type=int, help='Number of the PR that landed.')
    resync.add_argument(
        '--merge-commit-sha',
        required=True,
        help='SHA of the commit the PR landed as on the base branch.',
    )
    resync.set_defaults(handler=cmd_land_resync)


def _add_corpus_group(subparsers: Any) -> None:
    """Register the ``corpus`` verb group.

    Sub-verbs: ``epics``, ``enumerate``, ``read``, ``spec-skills``, ``cross-check``,
    ``surfaces``, ``declaration-currency``, ``verdicts``, ``lint-done-whens``,
    ``set-verdict``, ``dependencies``, ``append-deliverable``. All but
    ``set-verdict`` and ``append-deliverable`` are read-only; those two are the
    group's write actions. ``epics`` is the only one that takes no ``--slug``: its
    subject is the whole store rather than one epic in it.
    """
    corpus = subparsers.add_parser(
        'corpus',
        help=(
            'Epic spec corpus: enumerate the epic population, reconcile the queue '
            "against the plans/ specs in both directions, publish every spec's "
            'declared surface and derivation status, and read or stamp the '
            're-grounding verdict field.'
        ),
        allow_abbrev=False,
    )
    actions = corpus.add_subparsers(dest='corpus_action', required=True)

    epics = actions.add_parser(
        'epics',
        help=(
            'Enumerate every epic slug in the store, partitioned into active and '
            'archived, naming the roots walked and the population size (read-only; '
            'takes no --slug).'
        ),
        allow_abbrev=False,
    )
    epics.set_defaults(handler=cmd_corpus_epics)

    enumerate_specs = actions.add_parser(
        'enumerate',
        help=(
            'Reconcile the queue row files against plans/PLAN-*.md in both '
            'directions, every count carrying its population (read-only).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(enumerate_specs)
    enumerate_specs.set_defaults(handler=cmd_corpus_enumerate)

    dependencies = actions.add_parser(
        'dependencies',
        help=(
            "Publish every spec's declared dependencies with each dependency's current "
            'state and the dependency admission verdict (read-only).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(dependencies)
    dependencies.set_defaults(handler=cmd_corpus_dependencies)

    append_deliverable = actions.add_parser(
        'append-deliverable',
        help=(
            'Append one deliverable, read from a staged file, to a staged spec: number it, '
            'union its surface paths, append its Done-when clause, atomic replace.'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(append_deliverable)
    append_deliverable.add_argument('--plan', required=True, metavar='PLAN-NN', help='Staged plan id to append to.')
    append_deliverable.add_argument(
        '--file',
        required=True,
        metavar='PATH',
        help='Staged JSON deliverable file (title, surface, done_when; optional skills/persona).',
    )
    append_deliverable.set_defaults(handler=cmd_corpus_append_deliverable)

    read_spec = actions.add_parser(
        'read',
        help=('Return one staged spec file body through the sanctioned script-mediated read path (read-only).'),
        allow_abbrev=False,
    )
    _add_slug_arg(read_spec)
    read_spec.add_argument('--plan', required=True, metavar='PLAN-NN', help='Plan id whose spec body is returned.')
    read_spec.set_defaults(handler=cmd_corpus_read)

    skills_verb = actions.add_parser(
        'spec-skills',
        help=(
            "Report one staged spec's Skills/Persona declaration, the domain skills its surface maps to, "
            'and the emit verdict (read-only).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(skills_verb)
    skills_verb.add_argument('--plan', required=True, metavar='PLAN-NN', help='Plan id whose declaration is read.')
    skills_verb.set_defaults(handler=cmd_corpus_spec_skills)

    cross_check = actions.add_parser(
        'cross-check',
        help=(
            "Cross-check this epic's specs against sibling epics and live plans "
            'for duplicate work, on the two sibling-collision-check classes (read-only).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(cross_check)
    cross_check.set_defaults(handler=cmd_corpus_cross_check)

    surfaces = actions.add_parser(
        'surfaces',
        help=(
            "Publish every spec's declared Expected Surface, its derivation status "
            'and the population, so the disjointness gate is a parser decision '
            '(read-only).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(surfaces)
    surfaces.set_defaults(handler=cmd_corpus_surfaces)

    currency = actions.add_parser(
        'declaration-currency',
        help=(
            "Reconcile a landed footprint against OTHER staged specs' declared "
            'surfaces by symmetric difference with containment, reporting the '
            'footprint base anchor (read-only).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(currency)
    currency.add_argument(
        '--footprint-paths',
        required=True,
        help='Comma-separated repo-relative paths of the landed realized footprint.',
    )
    currency.add_argument(
        '--exclude-spec',
        required=False,
        default=None,
        help='Bare spec filename to exclude as the landed plans own spec (OTHER specs only).',
    )
    currency.add_argument(
        '--footprint-base',
        required=False,
        default=CURRENCY_DEFAULT_BASE,
        help=f'Footprint base anchor ref (default {CURRENCY_DEFAULT_BASE}).',
    )
    currency.set_defaults(handler=cmd_corpus_declaration_currency)

    verdicts = actions.add_parser(
        'verdicts',
        help='Parse every re-grounding verdict bullet across the corpus (read-only).',
        allow_abbrev=False,
    )
    _add_slug_arg(verdicts)
    verdicts.set_defaults(handler=cmd_corpus_verdicts)

    lint_done_whens = actions.add_parser(
        'lint-done-whens',
        help=(
            'Flag each Done-when that asks a "fails at" observation of behaviour it calls '
            'still/keeps/unchanged, and each "holds at" Done-when resting on a symbol a '
            'HYPOTHESIS claim names (read-only).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(lint_done_whens)
    lint_done_whens.set_defaults(handler=cmd_corpus_lint_done_whens)

    set_verdict = actions.add_parser(
        'set-verdict',
        help='Stamp one re-grounding verdict onto one claim or one section (replaces in place).',
        allow_abbrev=False,
    )
    _add_slug_arg(set_verdict)
    set_verdict.add_argument('--plan', required=True, metavar='PLAN-NN', help='Plan id whose spec carries the claim.')
    # Exactly one addressing mode, always. Making the pair required keeps
    # ``--claim-index`` a pure zero-based ordinal — the section address is its own
    # flag rather than a negative sentinel smuggled through the ordinal.
    address = set_verdict.add_mutually_exclusive_group(required=True)
    address.add_argument(
        '--claim-index',
        type=int,
        default=None,
        metavar='N',
        help="Zero-based index of the claim bullet within the spec's ## Claim Labels section.",
    )
    address.add_argument(
        '--section-scope',
        action='store_true',
        help=(
            'Stamp the ## Claim Labels section itself, for a section the claim parser '
            'could not read; refused for an absent, empty or parsed one.'
        ),
    )
    set_verdict.add_argument('--verdict', required=True, help=f'One of {sorted(VERDICT_VALUES)}.')
    set_verdict.add_argument(
        '--checked-at', required=True, metavar='SHA', help='The 7-40 hex HEAD sha the check ran against.'
    )
    set_verdict.add_argument(
        '--by', required=True, metavar='PRODUCER', help='Producer that wrote it, as {slug}/{verb}.'
    )
    set_verdict.add_argument(
        '--rescoped',
        required=True,
        help=f'One of {sorted(RESCOPED_VALUES)}; must be {NOT_APPLICABLE!r} unless the verdict is {CONTRADICTED!r}.',
    )
    set_verdict.add_argument(
        '--evidence', required=True, metavar='TEXT', help='Non-empty evidence text (may contain the separator).'
    )
    set_verdict.set_defaults(handler=cmd_corpus_set_verdict)


def _add_cleanup_group(subparsers: Any) -> None:
    """Register the ``cleanup`` verb group.

    Sub-verb: ``restart-check``, read-only. The cleanup verb's judgement half
    lives in ``workflow/cleanup.md``; this group carries only the deterministic
    readiness enumeration that doc calls.
    """
    cleanup = subparsers.add_parser(
        'cleanup',
        help='Cleanup-stage deterministic seams: report whether the session is safe to restart.',
        allow_abbrev=False,
    )
    actions = cleanup.add_subparsers(dest='cleanup_action', required=True)

    restart_check = actions.add_parser(
        'restart-check',
        help=(
            'Report one readiness verdict per signal — each with its evidence and '
            'its population — plus the floor over them (read-only).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(restart_check)
    restart_check.set_defaults(handler=cmd_cleanup_restart_check)


def _add_inbox_group(subparsers: Any) -> None:
    """Register the ``inbox`` verb group.

    Sub-verbs, in registration order: ``write``, ``amend``, ``supersede``,
    ``close-stream``, ``validate``, ``list``, ``read``, ``archive``,
    ``migrate-archive``, ``detect``, ``landing-check``. The handlers live in
    :mod:`_orchestrator_inbox`; this function only wires argv to them. Note what
    the surface deliberately does NOT expose: no output path, no sequence
    number, and no inbox directory — the write, correction and read
    targets are derived from ``--slug`` plus ``--sender-id`` / a validated
    ``--target-plan`` / a validated ``--plan-id`` / a bare ``--message``
    filename alone, which is what makes
    the ledger write-boundary carve-out enforced by construction.
    ``--target-plan`` does not widen it either: it selects BETWEEN the epic
    queue and the addressee mailbox ``inbox/to/{plan_id}/``, and its value is a
    validated identifier that becomes one path component, never a path.
    ``read --plan-id`` is the same construction on the read side — it composes
    the one mailbox address and reaches no other path in the epic tree, so the
    plan-side read stays a read of messages addressed to that plan rather than
    of the epic's own state. ``archive --as-name`` does not widen
    that carve-out: it is still a bare filename joined onto
    ``inbox/archive/{sender}/``, never a caller-supplied path, and it is
    additionally sender-constrained, so the archived name's sender provenance is
    preserved.
    """
    inbox = subparsers.add_parser(
        'inbox',
        help=(
            'Epic inbox channel and drain: append (queued, or delivered to a '
            'running target plan), correct (amend/supersede), end a sender '
            "stream, validate, list, read a plan's delivered mailbox, archive "
            "or fold the archive per sender, detect a plan's orchestration "
            "context, or check a landing's required facts."
        ),
        allow_abbrev=False,
    )
    actions = inbox.add_subparsers(dest='inbox_action', required=True)

    write = actions.add_parser(
        'write',
        help=("Append one {sender_id}-{NNN}.md message — to the epic queue, or to a running --target-plan's mailbox."),
        allow_abbrev=False,
    )
    _add_slug_arg(write)
    write.add_argument(
        '--sender-type',
        required=True,
        help=f'Sender class: one of {sorted(SENDER_TYPES)}.',
    )
    write.add_argument(
        '--sender-id',
        required=True,
        help="Sender identifier (a plan id); also the message filename's sender segment.",
    )
    write.add_argument('--kind', required=True, help=f'Payload kind: one of {sorted(KINDS)}.')
    write.add_argument(
        '--payload-file',
        required=True,
        help='Path to the staged markdown payload body (never inline text).',
    )
    write.add_argument(
        '--target-plan',
        required=False,
        default=None,
        help=(
            'Optional plan id the message is aimed at. When it names a plan that '
            'is currently RUNNING, the message is DELIVERED to that plan mailbox '
            'at inbox/to/{plan_id}/ (destination: mailbox) rather than queued, '
            'because the epic queue is drained between plans. Any other value — '
            'a landed, parked or unqueued plan, or the flag omitted — queues the '
            'message for the epic drain (destination: queue).'
        ),
    )
    write.set_defaults(handler=cmd_inbox_write)

    amend = actions.add_parser(
        'amend',
        help='Correct a filed message body in place, preserving created, stamping amended + a monotonic revision.',
        allow_abbrev=False,
    )
    _add_slug_arg(amend)
    amend.add_argument(
        '--message',
        required=True,
        metavar='NAME',
        help='Bare message filename inside the epic inbox/ directory.',
    )
    amend.add_argument(
        '--payload-file',
        required=True,
        help='Path to the staged markdown correction body (never inline text).',
    )
    amend.set_defaults(handler=cmd_inbox_amend)

    supersede = actions.add_parser(
        'supersede',
        help='Retire a filed message in favour of a named successor '
        '(tombstone-style: stays resolvable, stops presenting as live).',
        allow_abbrev=False,
    )
    _add_slug_arg(supersede)
    supersede.add_argument(
        '--message',
        required=True,
        metavar='NAME',
        help='Bare message filename to retire, inside the epic inbox/ directory.',
    )
    supersede.add_argument(
        '--by',
        required=True,
        metavar='NAME',
        help='Bare successor message filename; must resolve in the epic inbox/ or inbox/archive/.',
    )
    supersede.set_defaults(handler=cmd_inbox_supersede)

    close_stream = actions.add_parser(
        'close-stream',
        help="File a terminal lifecycle=stream-end marker declaring the sender's stream ended.",
        allow_abbrev=False,
    )
    _add_slug_arg(close_stream)
    close_stream.add_argument(
        '--sender-type',
        default='plan',
        help=f'Sender class: one of {sorted(SENDER_TYPES)} (default: plan).',
    )
    close_stream.add_argument(
        '--sender-id',
        required=True,
        help="Sender identifier whose stream is ending; the marker's sender segment.",
    )
    close_stream.add_argument(
        '--reason',
        default=None,
        help='Optional closing note; a default sentence is used when omitted.',
    )
    close_stream.set_defaults(handler=cmd_inbox_close_stream)

    validate = actions.add_parser(
        'validate',
        help='Validate one existing inbox message against the envelope schema.',
        allow_abbrev=False,
    )
    _add_slug_arg(validate)
    validate.add_argument(
        '--message',
        required=True,
        metavar='NAME',
        help='Bare message filename inside the epic inbox/ directory.',
    )
    validate.set_defaults(handler=cmd_inbox_validate)

    list_messages = actions.add_parser(
        'list',
        help='Enumerate the queued inbox messages with their validation verdicts.',
        allow_abbrev=False,
    )
    _add_slug_arg(list_messages)
    list_messages.set_defaults(handler=cmd_inbox_list)

    read = actions.add_parser(
        'read',
        help=(
            "Read the messages delivered to one plan's mailbox at "
            'inbox/to/{plan-id}/ (fail-open: never faults, and names which kind '
            'of zero it returned).'
        ),
        allow_abbrev=False,
    )
    _add_slug_arg(read)
    read.add_argument(
        '--plan-id',
        required=True,
        help=(
            'Plan id whose mailbox is read. Resolves the SAME (epic, plan) '
            'address inbox write delivers to, and becomes one validated path '
            'component — never a path.'
        ),
    )
    read.set_defaults(handler=cmd_inbox_read)

    archive_message = actions.add_parser(
        'archive',
        help='Retire one consumed message to inbox/archive/ (idempotent).',
        allow_abbrev=False,
    )
    _add_slug_arg(archive_message)
    archive_message.add_argument(
        '--message',
        required=True,
        metavar='NAME',
        help='Bare message filename inside the epic inbox/ directory.',
    )
    archive_message.add_argument(
        '--as-name',
        default=None,
        metavar='NAME',
        help=(
            'Recovery override for the archived destination filename, for a '
            'message stranded by a pre-fix sequence collision. Must still '
            "match {sender_id}-* for the source message's sender, or the "
            'call is refused with as_name_sender_mismatch.'
        ),
    )
    archive_message.set_defaults(handler=cmd_inbox_archive)

    migrate_archive = actions.add_parser(
        'migrate-archive',
        help='Fold a flat inbox/archive/ into per-sender subdirectories, reporting the count moved per sender.',
        allow_abbrev=False,
    )
    _add_slug_arg(migrate_archive)
    migrate_archive.set_defaults(handler=cmd_inbox_migrate_archive)

    detect = actions.add_parser(
        'detect',
        help="Classify a plan's request source_id as an orchestrated plan pointer.",
        allow_abbrev=False,
    )
    detect.add_argument(
        '--source-id',
        required=True,
        help='The request.md source_id value recorded by phase-1-init.',
    )
    detect.set_defaults(handler=cmd_inbox_detect)

    landing_check = actions.add_parser(
        'landing-check',
        help='Report whether a landing message carries the required '
        'machine-readable facts (the drain-completeness check).',
        allow_abbrev=False,
    )
    _add_slug_arg(landing_check)
    landing_check.add_argument(
        '--message',
        required=True,
        metavar='NAME',
        help='Bare landing message filename inside the epic inbox/ directory.',
    )
    landing_check.add_argument(
        '--declared-paths',
        required=False,
        default=None,
        help='Comma-separated repo-relative paths of the plan declared surface.',
    )
    landing_check.add_argument(
        '--realized-paths',
        required=False,
        default=None,
        help='Comma-separated repo-relative paths of the landing realized footprint.',
    )
    landing_check.add_argument(
        '--footprint-base',
        required=False,
        default=None,
        help='Footprint base anchor ref (defaults to the remote-tracking origin/main).',
    )
    landing_check.set_defaults(handler=cmd_inbox_landing_check)


def _add_profile_group(subparsers: Any) -> None:
    """The plan-profile surface: list the documents, read one epic's, set it."""
    profile = subparsers.add_parser(
        'profile',
        help=(
            "List the available plan-profile documents, read one epic's chosen "
            'profile, or set it validated against the documents present.'
        ),
        allow_abbrev=False,
    )
    actions = profile.add_subparsers(dest='profile_action', required=True)

    list_profiles = actions.add_parser(
        'list',
        help='List the plan-profile documents this install holds.',
        allow_abbrev=False,
    )
    list_profiles.set_defaults(handler=cmd_profile_list)

    get_profile = actions.add_parser(
        'get',
        help="Read one epic's plan_profile pointer and the document it names.",
        allow_abbrev=False,
    )
    _add_slug_arg(get_profile)
    get_profile.set_defaults(handler=cmd_profile_get)

    set_profile = actions.add_parser(
        'set',
        help="Set one epic's plan_profile, validated against the documents present.",
        allow_abbrev=False,
    )
    _add_slug_arg(set_profile)
    set_profile.add_argument(
        '--profile',
        required=True,
        metavar='NAME',
        help='Plan-profile name; must be one of the names `profile list` reports.',
    )
    set_profile.set_defaults(handler=cmd_profile_set)


@safe_main
def main() -> int:
    args = _build_arg_parser().parse_args()
    output_toon(args.handler(args))
    return 0


if __name__ == '__main__':
    main()
