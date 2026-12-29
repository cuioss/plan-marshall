#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the ``corpus`` verb group of the plan-orchestrator script.

Covers the four sub-verbs against a SCAFFOLDED FIXTURE EPIC under
``PLAN_BASE_DIR`` isolation — never the live ``truthful-signals`` tree:

- ``corpus enumerate``: the bidirectional reconciliation of the queue's
  ``queue/{PLAN-ID}.json`` row files against the ``plans/PLAN-*.md`` spec files,
  with every count riding beside the population it was computed over, an
  unreadable row file named rather than dropped, and a monolithic-layout ledger
  refused with ``legacy_layout``.
- ``corpus cross-check``: the cross-ledger duplication arm — this epic's specs
  scored against sibling epics (active and archived), the live plan set, and
  this epic's own corpus, on the two ``sibling-collision-check`` classes. BOTH
  sides of that comparison publish a whole-vocabulary derivation tally: the spec
  side over ``SURFACE_STATES``, and the candidate side per ``candidate_kind``
  over ``CANDIDATE_DERIVATION_STATES``, each riding with the candidate
  population it was computed over. Two entries the store walks reach are never
  candidates and are left out of those populations before anything is counted:
  the queried epic's own dated archive snapshot (``{slug}-YY-MM-DD`` or
  ``{slug}-YY-MM-DD-NN`` in the archived root, while the slug has a live tree)
  and the plan-less sentinel's directory in the plan store. The payload names
  each exclusion with a stated count, and each is pinned as a matched pair: the
  exclusion itself, beside the near-misses that must still be enumerated and
  compared — a distinct archived epic, another slug's dated snapshot, names
  outside the suffix grammar, the dated name in the active root, an
  archived-only queried slug, and a real plan with no captured footprint.
  Beside that scan population the payload publishes the launch-gate population:
  a spec on a ``launched`` or ``running`` row, anything that could not be read,
  and every live plan. Every other spec is counted under one declared exclusion
  reason, and each reason is pinned as a matched pair with the fail-closed
  near-miss that keeps the same spec in the gate population — an unreadable row
  file, header, queue or spec file, a spec joining no row or two, and a row
  status outside the vocabulary. The scan-population keys and both match lists
  are pinned as unchanged by the row status the gate reads. A store-shaped
  fixture — several archived sibling epics, one active sibling epic, one live
  plan — pins the verdict two own candidates get against mostly finished work,
  and the overlap threshold is pinned on both sides of two shared files.
- ``corpus verdicts``: the sole interpreter of the re-grounding verdict field —
  one control per row of the admission table in
  ``persona-plan-orchestrator/standards/orchestration-model.md``
  § Re-Grounding Verdict Field.
- ``corpus set-verdict``: the sole emitter of that field — in-place replacement,
  and each rejection path proven to reject WITHOUT writing.

Every detector carries a matched pair. The positive controls are seeded defects
(an orphan row, an orphan spec, an unreadable spec, a blocking verdict); the
negative controls are legitimate near-misses that must stay silent (a fully
reconciled corpus, a ``running`` row that is present-but-excluded rather than
missing, an ``unverifiable`` verdict that must NOT be read as a refutation).

A further group pins the fenced-code-block state every line-wise markdown scan
carries. A ``#`` comment inside a fence is not a heading and a ``- item`` inside
one is not a bullet; admitting either truncates the enclosing section, which
drops Expected Surface paths behind a confident no-overlap and makes later
claims vanish from ``--claim-index`` addressing. Each detector there carries a
matched pair, because suppression that also disabled real headings would be a
different defect wearing the same green. The delimiter comparison is pinned on
both sides of the run-LENGTH boundary — a four-backtick block carrying a
three-backtick example, with the shorter, equal and longer closes around it —
because a mask that compares only the delimiter CHARACTER passes every
same-length case while leaving a nested block's body unmasked.

The last group pins the INDENTATION boundary of the same scanners. CommonMark
bounds a fence delimiter and an ATX heading to three spaces of leading
indentation and counts a tab as four columns, so a four-space- or tab-indented
delimiter inside a block is body text rather than a close. The controls
deliberately STRADDLE that boundary — one, two and three spaces on the
permitted side, four spaces and four tab-bearing forms on the rejected side,
each parametrized over a published population — because the preceding rounds
each wrote controls that sat entirely on one side of the clause they moved,
which is how a scanner passed three reviews while still disagreeing with the
rendered document. Both directions across the boundary are pinned, since an
over-indented delimiter must fail to OPEN a block as well as fail to close one,
and the consumer-level and WRITE-path consequences are pinned beside the mask:
an Expected Surface list that still yields every declared path, and a
``--claim-index`` that still addresses the intended bullet rather than a line
inside a fenced example.

A doc-contract group ties the documents that state the launch-gate contract to
the code: Step 4 of ``orchestrate.md`` names the candidate's own comparison row,
``SKILL.md`` § ``corpus cross-check`` names every key the handler returns, the
reading contract names every exclusion reason, and no site still states the
superseded rule that an overlapping plan is always sequenced. Each of those
checks has a control that removes the key or restores the phrase.

Non-vacuity is guarded on three fronts rather than assumed: the
fixture-materialization guard below fails loudly when the fixture epic did not
land on disk; the single-implementation guard enumerates the marketplace Python
surface at test time rather than asserting against a hard-coded file list; and
the indentation group closes with pre-fix negative fixtures carrying the
superseded scanners verbatim, so the bound is proven to have CHANGED the match
set rather than merely to be present.

Note on the rejection contract: these scripts follow the canonical output
contract, so a rejected call returns a ``status: error`` TOON envelope rather
than raising a Python exception. Each rejection test therefore asserts BOTH the
error envelope AND that the spec file is byte-identical afterwards — the "rejects
instead of writing" obligation is about the disk, not about the exception type.
"""

import argparse
import copy
import json
import re
from pathlib import Path
from typing import Any

import pytest
from _dispatch_roster import section_lines
from _ledger_fixtures import epic_spec_name, write_epic_tree, write_ledger, write_legacy_status
from marketplace_paths import NO_PLAN_SENTINEL

from conftest import (
    MARKETPLACE_ROOT,
    PROJECT_ROOT,
    get_script_path,
    load_script_module,
    parse_ns,
    run_script,
)

#: The orchestrator script's address, as module-level string constants so every
#: ``parse_ns`` call below stays statically resolvable.
_ORCH_BUNDLE = 'plan-marshall'
_ORCH_SKILL = 'plan-orchestrator'
_ORCH_SCRIPT = 'orchestrator.py'

SCRIPT_PATH = get_script_path(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT)

_orch = load_script_module('plan-marshall', 'plan-orchestrator', 'orchestrator.py', 'orchestrator_script')

#: The relocated SINGLE reader of ``## Expected Surface``, which ``orchestrator.py``
#: now consumes instead of carrying its own parse.
#:
#: Registered under an explicit, collision-proof name rather than its stem: the
#: ``tools-epic-surface-partition`` suites import ``epic_spec_parser`` plainly, and
#: publishing this load under that stem would displace theirs and trip
#: ``test_conftest_loader_contract``'s registration-collision guard. The three
#: addressing arguments are module-level string constants so the call stays
#: statically resolvable to that guard's walker.
_SURFACE_BUNDLE = 'plan-marshall'
_SURFACE_SKILL = 'script-shared'
_SURFACE_SCRIPT = 'epic_spec_parser.py'
_SURFACE_MODULE_NAME = 'epic_spec_parser_orchestrator_corpus_tests'

_surface_reader = load_script_module(_SURFACE_BUNDLE, _SURFACE_SKILL, _SURFACE_SCRIPT, module_name=_SURFACE_MODULE_NAME)

cmd_corpus_enumerate = _orch.cmd_corpus_enumerate
cmd_corpus_cross_check = _orch.cmd_corpus_cross_check
cmd_corpus_surfaces = _orch.cmd_corpus_surfaces
cmd_corpus_declaration_currency = _orch.cmd_corpus_declaration_currency
SURFACE_STATES = _orch.SURFACE_STATES
SURFACE_DECLARATIVE = _orch.SURFACE_DECLARATIVE
SURFACE_DERIVED = _orch.SURFACE_DERIVED
SURFACE_PROSE = _orch.SURFACE_PROSE
SURFACE_ABSENT = _orch.SURFACE_ABSENT
SURFACE_UNREADABLE = _orch.SURFACE_UNREADABLE
SURFACE_INDETERMINATE_STATES = _orch.SURFACE_INDETERMINATE_STATES
# Non-vacuity guard for the `sorted(SURFACE_INDETERMINATE_STATES)` parametrize below —
# an empty vocabulary would silently drop that arm to zero cases instead of failing loudly.
assert SURFACE_INDETERMINATE_STATES, 'SURFACE_INDETERMINATE_STATES must not be empty'
CANDIDATE_KINDS = _orch.CANDIDATE_KINDS
CANDIDATE_KIND_SIBLING_EPIC_SPEC = _orch.CANDIDATE_KIND_SIBLING_EPIC_SPEC
CANDIDATE_KIND_LIVE_PLAN = _orch.CANDIDATE_KIND_LIVE_PLAN
CANDIDATE_KIND_CORPUS_SPEC = _orch.CANDIDATE_KIND_CORPUS_SPEC
CANDIDATE_DERIVATION_STATES = _orch.CANDIDATE_DERIVATION_STATES
CANDIDATE_COMPARABLE = _orch.CANDIDATE_COMPARABLE
CANDIDATE_INDETERMINATE = _orch.CANDIDATE_INDETERMINATE
CANDIDATE_UNREADABLE = _orch.CANDIDATE_UNREADABLE
CANDIDATE_NON_CONTRIBUTING_STATES = _orch.CANDIDATE_NON_CONTRIBUTING_STATES
GATE_EXCLUSION_REASONS = _orch.GATE_EXCLUSION_REASONS
GATE_EXCLUDED_EPIC_ARCHIVED = _orch.GATE_EXCLUDED_EPIC_ARCHIVED
GATE_EXCLUDED_EPIC_CLOSED = _orch.GATE_EXCLUDED_EPIC_CLOSED
GATE_EXCLUDED_ROW_TERMINAL = _orch.GATE_EXCLUDED_ROW_TERMINAL
GATE_EXCLUDED_ROW_NOT_IN_FLIGHT = _orch.GATE_EXCLUDED_ROW_NOT_IN_FLIGHT
IN_FLIGHT_PLAN_STATUSES = _orch.IN_FLIGHT_PLAN_STATUSES
LIVE_PLAN_STATUSES = _orch.LIVE_PLAN_STATUSES
VALID_STATUS_VOCABULARY = _orch.VALID_STATUS_VOCABULARY
# Non-vacuity guard for the cross-product sweeps over the exclusion vocabulary —
# an empty tuple would reduce every such sweep to zero rows instead of failing.
assert GATE_EXCLUSION_REASONS, 'GATE_EXCLUSION_REASONS must not be empty'
CURRENCY_AGREE = _orch.CURRENCY_AGREE
CURRENCY_DISAGREE = _orch.CURRENCY_DISAGREE
CURRENCY_VACUOUS = _orch.CURRENCY_VACUOUS
CURRENCY_UNEVALUATED = _orch.CURRENCY_UNEVALUATED
CURRENCY_STATES = _orch.CURRENCY_STATES
cmd_corpus_verdicts = _orch.cmd_corpus_verdicts
cmd_corpus_set_verdict = _orch.cmd_corpus_set_verdict
format_verdict_line = _orch._format_verdict_line
parse_verdict_text = _orch._parse_verdict_text
fenced_mask = _orch._fenced_mask
section_span = _orch._section_span
parse_claim_section = _orch._parse_claim_section
build_arg_parser = _orch._build_arg_parser
CLAIM_LABELS_HEADING_RE = _orch.CLAIM_LABELS_HEADING_RE
HEADING_RE = _orch._HEADING_RE


def expected_surface_paths(text: str, tmp_path: Path) -> set:
    """Resolve a spec's declared surface through the relocated single reader.

    The retired ``orchestrator._expected_surface_paths`` took the spec TEXT; the
    single reader takes the spec PATH, because it resolves directory, recursive
    glob and bullet-relative entries against the repository root rather than
    matching named files by regex. The fixture text is therefore written under
    ``tmp_path`` and classified from there, and the repo root passed in is the
    real ``PROJECT_ROOT`` — the declared fixture paths are real repo paths, and
    the reader only treats an entry as rooted when its first segment exists.

    A spec carrying no ``## Expected Surface`` section resolves to the empty set,
    which is what the retired reader returned for that case too; the distinct
    third state that absence resolves to at the GATE is
    ``orchestrator._row_surface``'s ``(no expected surface section)`` marker.
    """
    spec = tmp_path / 'PLAN-01-fixture.md'
    # ``parents=True`` so a caller resolving two specs in one test can pass two
    # distinct sub-directories of its ``tmp_path`` without creating them first.
    spec.parent.mkdir(parents=True, exist_ok=True)
    spec.write_text(text, encoding='utf-8')
    try:
        claim = _surface_reader.classify_spec(spec, PROJECT_ROOT)
    except _surface_reader.UnclassifiableSpecError:
        return set()
    return {entry.path for entry in claim.claimed}


VERDICT_KEYS = _orch.VERDICT_KEYS
VERDICT_SEPARATOR = _orch.VERDICT_SEPARATOR
VERDICT_VALUES = _orch.VERDICT_VALUES
RESCOPED_VALUES = _orch.RESCOPED_VALUES
CLAIM_SECTION_STATES = _orch.CLAIM_SECTION_STATES
CLAIM_SECTION_ABSENT = _orch.CLAIM_SECTION_ABSENT
CLAIM_SECTION_EMPTY = _orch.CLAIM_SECTION_EMPTY
CLAIM_SECTION_UNREADABLE = _orch.CLAIM_SECTION_UNREADABLE
CLAIM_SECTION_PARSED = _orch.CLAIM_SECTION_PARSED

classify_staleness = _orch.classify_staleness
STALENESS_BASES = _orch.STALENESS_BASES
STALENESS_HEAD_UNCHANGED = _orch.STALENESS_HEAD_UNCHANGED
STALENESS_SURFACE_UNCHANGED = _orch.STALENESS_SURFACE_UNCHANGED
STALENESS_SURFACE_TOUCHED = _orch.STALENESS_SURFACE_TOUCHED
STALENESS_SURFACE_NOT_DECLARATIVE = _orch.STALENESS_SURFACE_NOT_DECLARATIVE
STALENESS_DIFF_UNAVAILABLE = _orch.STALENESS_DIFF_UNAVAILABLE
STALENESS_VERDICT_UNPARSED = _orch.STALENESS_VERDICT_UNPARSED

SLUG = 'fixture-corpus-epic'
FIXED_TIMESTAMP = '2020-01-01T00:00:00Z'
SHA = '9f3a1c2'
OTHER_SHA = 'abc1234'
PRODUCER = 'fixture-corpus-epic/cleanup'


# =============================================================================
# Parser-derived argument namespaces
# =============================================================================
#
# One hoisted namespace per corpus sub-verb, built by the orchestrator's OWN
# parser so each carries every default the production CLI applies rather than
# only the fields a test author remembered. ``parse_ns`` re-executes the script
# module on every call, so these live at module scope and a test needing a
# variant derives it through :func:`_variant` instead of parsing again.
#
# ``register=False`` throughout: only the namespace is wanted here, and
# publishing ``orchestrator`` in ``sys.modules`` would displace the registration
# other modules in this directory rely on.


def _variant(base: argparse.Namespace, **overrides: Any) -> argparse.Namespace:
    """Derive a namespace from a hoisted parser-derived base.

    The base supplies every parser default; ``overrides`` names only the fields
    this call differs in. A shallow copy is enough because a namespace's values
    are the parser's own scalars, and the base must stay unmutated for the other
    tests sharing it.
    """
    derived = copy.copy(base)
    for field, value in overrides.items():
        setattr(derived, field, value)
    return derived


_ENUMERATE_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'corpus',
    'enumerate',
    '--slug',
    SLUG,
    register=False,
)

_CROSS_CHECK_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'corpus',
    'cross-check',
    '--slug',
    SLUG,
    register=False,
)

_SURFACES_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'corpus',
    'surfaces',
    '--slug',
    SLUG,
    register=False,
)

_VERDICTS_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'corpus',
    'verdicts',
    '--slug',
    SLUG,
    register=False,
)

#: The ``set-verdict`` base carries every one of that verb's nine flags, so a
#: caller overriding one still gets the other eight from the parser.
_SET_VERDICT_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'corpus',
    'set-verdict',
    '--slug',
    SLUG,
    '--plan',
    'PLAN-01',
    '--claim-index',
    '0',
    '--verdict',
    'corroborated',
    '--checked-at',
    SHA,
    '--by',
    PRODUCER,
    '--rescoped',
    'n/a',
    '--evidence',
    'holds at this sha',
    register=False,
)

# --- cross-check fixtures --------------------------------------------------

SIBLING_SLUG = 'fixture-sibling-epic'
ARCHIVED_SLUG = 'fixture-archived-epic'
LIVE_PLAN_ID = 'fixture-live-plan'

#: A concrete repo-relative path a spec declares in its ``## Expected Surface``
#: and a candidate carries on its own surface — the file-overlap class's input.
SHARED_PATH = 'marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py'
#: A DIFFERENT concrete path, so every file-overlap negative control is a real
#: non-empty surface that simply does not intersect — never an empty one.
OTHER_PATH = 'marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_sibling_collision.py'
#: A lesson two documents both cite. A real file path and a real shared
#: reference, but NOT an orchestrator spec pointer — the near-miss the
#: deliberately narrow ``SPEC_POINTER_RE`` exists to keep silent.
SHARED_LESSON = '.plan/local/lessons-learned/LESSON-001-shared-origin.md'
#: A THIRD real path, cited outside the ``## Expected Surface`` section. The
#: section boundary must still exclude it once fenced lines stop truncating the
#: body — widening the body past a fenced comment is not the same as unbounding it.
OUTSIDE_PATH = 'marketplace/bundles/plan-marshall/skills/manage-files/scripts/manage-files.py'

_CURRENCY_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'corpus',
    'declaration-currency',
    '--slug',
    SLUG,
    '--footprint-paths',
    SHARED_PATH,
    register=False,
)


# =============================================================================
# Fixture builders
# =============================================================================


def _epic_dir(plan_context, slug: str = SLUG) -> Path:
    return Path(plan_context.fixture_dir) / 'orchestrator' / slug


def _row(plan_id: str, status: str = 'staged') -> dict:
    return {
        'id': plan_id,
        'slug': plan_id.lower(),
        'workstream': 'WS-01',
        'status': status,
        'plan_marshall_plan_id': '',
        'pr': '',
        'landing': '',
    }


def _write_status(
    plan_context,
    rows: list,
    slug: str = SLUG,
    *,
    phase: str = 'orchestrating',
    epic_dir: Path | None = None,
) -> Path:
    """Seed a per-concern kind=orchestrator ledger; return the header path.

    Seeded through ``_ledger_fixtures.write_ledger``, so the queue lands as one
    ``queue/{PLAN-ID}.json`` per row rather than as a ``plans[]`` array.

    ``phase`` is the header phase the launch-gate filter reads for a sibling
    epic. ``epic_dir`` retargets the write at an explicit epic tree — the
    archived root in particular, which ``slug`` alone cannot address — exactly
    as :func:`_write_spec`'s parameter of the same name does.
    """
    doc = {
        'kind': 'orchestrator',
        'title': 'Fixture Corpus Epic',
        'phase': phase,
        'workstreams': ['WS-01'],
        'plans': rows,
        'resume_anchor': 'fixture',
        'metadata': {},
        'created': FIXED_TIMESTAMP,
    }
    return write_ledger(_epic_dir(plan_context, slug) if epic_dir is None else epic_dir, doc)


#: The default ``## Expected Surface`` body. ``a.py`` is a bare FILE NAME, so the
#: reader reports it as an unresolved entry rather than a claimed path — a spec
#: written without an explicit surface contributes NOTHING to the file-overlap
#: class, and its one unresolved entry is the report D2's parser change added.
_DEFAULT_SURFACE = ['- OBSERVED: `a.py` — `f`']

_DEFAULT_CLAIM = '- OBSERVED: a claim — read at `a.py` § `f`'


def _spec_text(
    claim_lines: list,
    surface_lines: list | None = None,
    objective: str = 'Fixture objective.',
) -> str:
    """Render a minimal spec carrying ``## Claim Labels`` and ``## Expected Surface``.

    ``objective`` and ``surface_lines`` are separately addressable because the
    two sections mean different things to ``corpus cross-check``: the surface is
    the declared file set the overlap class compares, while the objective is
    ordinary prose whose paths must NOT be read as a surface.
    """
    lines = [
        '# PLAN-NN: Fixture',
        '',
        '## Objective',
        '',
        objective,
        '',
        '## Claim Labels',
        '',
        *claim_lines,
        '',
        '## Expected Surface',
        '',
        *(_DEFAULT_SURFACE if surface_lines is None else surface_lines),
    ]
    return '\n'.join(lines) + '\n'


def _write_spec(
    plan_context,
    name: str,
    claim_lines: list | None = None,
    *,
    epic_dir: Path | None = None,
    surface_lines: list | None = None,
    objective: str = 'Fixture objective.',
) -> Path:
    """Write one spec file, defaulting to this fixture epic's ``plans/`` dir.

    ``epic_dir`` retargets the write at a sibling epic (active or archived) so
    the cross-check's candidate populations can be materialized with the same
    builder the own-corpus tests use.
    """
    root = _epic_dir(plan_context) if epic_dir is None else epic_dir
    path = root / 'plans' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    # ``is None`` rather than falsy: the EMPTY list is a meaningful fixture (a
    # present-but-empty claim section), and a falsy test would silently swap it
    # for the default one-claim body — the exact collapse this module now pins.
    body = [_DEFAULT_CLAIM] if claim_lines is None else claim_lines
    path.write_text(_spec_text(body, surface_lines, objective), encoding='utf-8')
    return path


def _write_spec_without_surface_section(plan_context, name: str) -> Path:
    """Write one spec carrying NO ``## Expected Surface`` heading at all.

    ``_spec_text`` always writes the heading, which is precisely the variable the
    ``absent`` derivation status turns on, so that section is omitted here rather
    than emptied. The distinction is the point: a spec that declared NO surface
    and a spec whose surface resolves to NOTHING are different facts, and only
    the first is a spec-authoring gap.
    """
    lines = [
        '# PLAN-NN: Fixture',
        '',
        '## Objective',
        '',
        'Fixture objective.',
        '',
        '## Claim Labels',
        '',
        _DEFAULT_CLAIM,
    ]
    path = _epic_dir(plan_context) / 'plans' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return path


def _spec_text_without_claim_section() -> str:
    """Render a spec carrying NO ``## Claim Labels`` heading at all.

    ``_spec_text`` always writes the heading, which is precisely the variable the
    ``absent`` state turns on, so that section is omitted here rather than
    emptied.
    """
    lines = [
        '# PLAN-NN: Fixture',
        '',
        '## Objective',
        '',
        'Fixture objective.',
        '',
        '## Expected Surface',
        '',
        *_DEFAULT_SURFACE,
    ]
    return '\n'.join(lines) + '\n'


def _write_spec_without_claim_section(plan_context, name: str) -> Path:
    """Write one spec whose claim section is ABSENT — a legitimately empty population."""
    path = _epic_dir(plan_context) / 'plans' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_spec_text_without_claim_section(), encoding='utf-8')
    return path


def _archived_epic_dir(plan_context, slug: str) -> Path:
    """The ARCHIVED home of one epic — the second store root the scan walks."""
    return Path(plan_context.fixture_dir) / 'archived-orchestrators' / slug


def _pointer(spec_name: str, slug: str = SLUG, store: str = 'orchestrator') -> str:
    """Render the on-disk spec-pointer text a ``source_id`` or a spec carries."""
    return f'.plan/{store}/{slug}/plans/{spec_name}'


def _surface(*paths: str) -> list:
    """Render an ``## Expected Surface`` body declaring ``paths``."""
    return [f'- OBSERVED: `{path}` — `f`' for path in paths]


def _write_live_plan(
    plan_context,
    plan_id: str,
    source_id: str = '',
    affected_files: list | None = None,
) -> Path:
    """Materialize one ACTIVE plan — the OTHER ledger the cross-check reaches into.

    A plan directory counts as active only when it carries the ``status.json``
    sentinel, so the sentinel is written even though the cross-check reads only
    ``request.md`` (for the origin) and ``references.json`` (for the surface).
    """
    plan_dir: Path = plan_context.plan_dir_for(plan_id)
    (plan_dir / 'status.json').write_text(json.dumps({'plan_id': plan_id}), encoding='utf-8')
    (plan_dir / 'request.md').write_text(
        '\n'.join(
            [
                f'# Request: {plan_id}',
                '',
                f'plan_id: {plan_id}',
                'source: orchestrator',
                f'source_id: {source_id}',
                '',
                '## Clarified Request',
                '',
                'Fixture live plan.',
            ]
        )
        + '\n',
        encoding='utf-8',
    )
    (plan_dir / 'references.json').write_text(
        json.dumps({'affected_files': list(affected_files or [])}), encoding='utf-8'
    )
    return plan_dir


def _verdict_bullet(verdict: str, rescoped: str, evidence: str = 'checked', checked_at: str = SHA) -> str:
    body = VERDICT_SEPARATOR.join(
        (
            f'verdict: {verdict}',
            f'checked_at: {checked_at}',
            f'by: {PRODUCER}',
            f'rescoped: {rescoped}',
            f'evidence: {evidence}',
        )
    )
    return f'  - {body}'


def _set_verdict_args(
    plan: str,
    claim_index: int | None,
    verdict: str = 'corroborated',
    rescoped: str = 'n/a',
    evidence: str = 'holds at this sha',
    checked_at: str = SHA,
    by: str = PRODUCER,
    slug: str = SLUG,
    section_scope: bool = False,
) -> argparse.Namespace:
    """Derive a complete ``set-verdict`` namespace from the parser-built base.

    ``claim_index`` and ``section_scope`` are the two addressing modes argparse
    declares as a REQUIRED mutually exclusive pair. This builder does not enforce
    the exclusivity — that is argparse's job, pinned separately — so a caller may
    construct either mode, and the section mode passes ``claim_index=None``
    exactly as the parser's default would.
    """
    return _variant(
        _SET_VERDICT_ARGS,
        slug=slug,
        plan=plan,
        claim_index=claim_index,
        section_scope=section_scope,
        verdict=verdict,
        checked_at=checked_at,
        by=by,
        rescoped=rescoped,
        evidence=evidence,
    )


def _section_scope_args(plan: str, **overrides) -> argparse.Namespace:
    """The ``--section-scope`` addressing mode: no ordinal, section flag set."""
    return _set_verdict_args(plan, None, section_scope=True, **overrides)


# =============================================================================
# corpus enumerate — population guard and the two directions
# =============================================================================


class TestCorpusEnumeratePopulation:
    def test_should_report_a_materialized_fixture_population(self, plan_context):
        """Non-empty-population guard: a fixture that did not land must fail loudly."""
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        _write_spec(plan_context, 'PLAN-02-beta.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['status'] == 'success'
        assert result['operation'] == 'corpus-enumerate'
        assert result['rows_total'] == 2, 'fixture queue did not materialize'
        assert result['specs_total'] == 2, 'fixture spec files did not materialize'
        assert result['rows_scanned'] == 2
        assert result['specs_scanned'] == 2

    def test_should_ride_every_count_beside_its_population(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        for count_field, population_field in (
            ('rows_without_spec_count', 'rows_total'),
            ('specs_without_row_count', 'specs_total'),
            ('unreadable_count', 'specs_total'),
        ):
            assert count_field in result
            assert population_field in result

    def test_should_error_when_status_json_missing(self, plan_context):
        result = cmd_corpus_enumerate(_variant(_ENUMERATE_ARGS, slug='absent-corpus-epic'))

        assert result['status'] == 'error'
        assert result['error'] == 'file_not_found'

    def test_should_refuse_a_legacy_layout_ledger_rather_than_read_it_as_empty(self, plan_context):
        write_legacy_status(
            _epic_dir(plan_context),
            {'kind': 'orchestrator', 'phase': 'orchestrating', 'plans': [_row('PLAN-01')], 'resume_anchor': ''},
        )
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['status'] == 'error'
        assert result['error'] == 'legacy_layout'

    def test_should_name_an_unreadable_row_file_apart_from_the_orphans(self, plan_context):
        # An unread row is neither reconciled nor orphaned: it is named, and it
        # contributes to neither direction's count.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        (_epic_dir(plan_context) / 'queue' / 'PLAN-02.json').write_text('<<<<<<< ours\n', encoding='utf-8')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['status'] == 'success'
        assert result['unreadable_row_count'] == 1
        assert result['unreadable_rows'] == ['PLAN-02.json']
        assert result['rows_total'] == 1
        assert result['rows_without_spec_count'] == 0

    def test_should_reject_invalid_slug(self, plan_context):
        result = cmd_corpus_enumerate(_variant(_ENUMERATE_ARGS, slug='../evil'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_slug'


class TestCorpusEnumerateDirections:
    """The two directions are separate defects with separate causes."""

    def test_should_report_a_seeded_orphan_row(self, plan_context):
        # Positive control for direction one: a queue row whose spec is absent.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['rows_without_spec'] == [{'id': 'PLAN-02', 'status': 'staged'}]
        assert result['rows_without_spec_count'] == 1
        assert result['specs_without_row_count'] == 0

    def test_should_report_a_seeded_orphan_spec(self, plan_context):
        # Positive control for direction two, asserted INDEPENDENTLY of the first.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        _write_spec(plan_context, 'PLAN-09-unqueued.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['specs_without_row'] == ['PLAN-09-unqueued.md']
        assert result['specs_without_row_count'] == 1
        assert result['rows_without_spec_count'] == 0

    def test_should_report_zero_in_both_directions_for_a_reconciled_corpus(self, plan_context):
        # Negative control: a legitimate near-miss (a real, fully-reconciled
        # corpus), not an empty input — an empty corpus would report zero
        # vacuously.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        _write_spec(plan_context, 'PLAN-02-beta.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['rows_without_spec_count'] == 0
        assert result['specs_without_row_count'] == 0
        assert result['rows_total'] == 2
        assert result['specs_total'] == 2

    def test_should_not_confuse_a_prefix_row_id_with_a_longer_one(self, plan_context):
        # PLAN-1 must not claim PLAN-10's spec: the separating hyphen is what
        # keeps the exact-or-prefix match honest.
        _write_status(plan_context, [_row('PLAN-1')])
        _write_spec(plan_context, 'PLAN-10-decoy.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['rows_without_spec_count'] == 1
        assert result['specs_without_row'] == ['PLAN-10-decoy.md']

    def test_should_enumerate_from_the_queue_rows_not_from_a_plans_glob(self, plan_context):
        """The authority is the queue rows; a ``plans/`` glob returns a DIFFERENT set."""
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-02-orphan.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        glob_stems = sorted(path.stem for path in (_epic_dir(plan_context) / 'plans').glob('PLAN-*.md'))
        row_ids = sorted(row['id'] for row in result['rows'])
        assert row_ids == ['PLAN-01']
        assert glob_stems == ['PLAN-02-orphan']
        assert row_ids != glob_stems
        assert result['rows_without_spec_count'] == 1
        assert result['specs_without_row_count'] == 1


class TestCorpusEnumerateRunningExclusion:
    def test_should_report_a_running_row_as_present_but_excluded(self, plan_context):
        # Positive control: the running row is ENUMERATED, carrying its reason.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='running')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        _write_spec(plan_context, 'PLAN-02-beta.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        by_id = {row['id']: row for row in result['rows']}
        assert set(by_id) == {'PLAN-01', 'PLAN-02'}, 'a running row was omitted rather than excluded'
        assert by_id['PLAN-02']['excluded_reason'] == 'running'

    def test_should_leave_a_staged_row_unexcluded(self, plan_context):
        # Negative control: exclusion is status-scoped, not blanket.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['rows'][0]['excluded_reason'] == ''

    def test_should_tally_rows_by_status_over_the_scanned_population(self, plan_context):
        _write_status(
            plan_context,
            [_row('PLAN-01'), _row('PLAN-02', status='running'), _row('PLAN-03', status='shipped')],
        )

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['status_tally'] == [
            {'status': 'running', 'count': 1},
            {'status': 'shipped', 'count': 1},
            {'status': 'staged', 'count': 1},
        ]
        assert sum(entry['count'] for entry in result['status_tally']) == result['rows_total']


class TestCorpusEnumerateUnreadable:
    def test_should_report_an_unreadable_spec_without_aborting(self, plan_context):
        # Positive control: report-never-skip. The enumeration still completes.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        broken = _epic_dir(plan_context) / 'plans' / 'PLAN-02-broken.md'
        broken.write_bytes(b'\xff\xfe not valid utf-8 \xff')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['status'] == 'success'
        assert result['unreadable'] == [{'spec': 'PLAN-02-broken.md', 'error': 'unreadable'}]
        assert result['unreadable_count'] == 1
        assert result['specs_total'] == 2
        assert result['specs_scanned'] == 1, 'the unreadable spec must not count as scanned'

    def test_should_report_no_unreadable_specs_for_a_healthy_corpus(self, plan_context):
        # Negative control: a real corpus of readable specs, not an empty one.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        assert result['unreadable'] == []
        assert result['unreadable_count'] == 0
        assert result['specs_scanned'] == result['specs_total'] == 1


# =============================================================================
# corpus verdicts — one control per admission-table row
# =============================================================================

# --- claim-section parse-coverage fixtures -----------------------------------
#
# One fixture per authoring form the four-member parse-coverage vocabulary has to
# tell apart. The two UNREADABLE forms are the ones the collapsed parser reported
# as an empty claim population; the empty and absent pair are the matched
# negative controls that keep the resulting block attributable to unreadability
# alone rather than to any spec that declares no claims.

#: A claim section authored as a markdown TABLE — content the parser cannot
#: address, because a claim is read only as a top-level ``- `` bullet.
_TABLE_CLAIM_SECTION = [
    '| Claim | Confirm at |',
    '|-------|------------|',
    '| the write seam is single | `a.py` § `f` |',
]

#: A claim section authored as PROSE — the second known-blind form.
_PROSE_CLAIM_SECTION = [
    'The write seam is single: every stamp goes through `a.py` § `f`, verify at outline.',
]

#: A body whose ONLY non-blank content sits inside a fence. The parser
#: deliberately never reads a fenced ``- item`` as a claim, so by the stated
#: conservative rule this section is EMPTY rather than unreadable.
_FENCED_ONLY_CLAIM_SECTION = [
    '```text',
    '- OBSERVED: an illustrative claim — read at `a.py` § `f`',
    '```',
]

#: A present-but-empty claim section.
_EMPTY_CLAIM_SECTION: list = []


def _section_verdict_bullet(
    verdict: str = 'corroborated',
    rescoped: str = 'n/a',
    evidence: str = 'the section is settled as a whole',
) -> str:
    """A TOP-LEVEL verdict bullet — the SECTION-scoped verdict, not a claim's.

    Built from :func:`_verdict_bullet` so both scopes are formatted by one
    fixture body; only the nesting differs, which is exactly the distinction the
    parser reads.
    """
    return _verdict_bullet(verdict, rescoped, evidence).lstrip()


_ADMISSION_CLAIMS = [
    '- HYPOTHESIS: absent clause — confirm/refute at `a.py` § `f` (verify-at-outline)',
    '- HYPOTHESIS: corroborated clause — confirm/refute at `a.py` § `f` (verify-at-outline)',
    _verdict_bullet('corroborated', 'n/a', 'the branch is present at this sha'),
    '- HYPOTHESIS: unverifiable clause — confirm/refute at `a.py` § `f` (verify-at-outline)',
    _verdict_bullet('unverifiable', 'n/a', 'the population could not be reached'),
    '- HYPOTHESIS: absorbed clause — confirm/refute at `a.py` § `f` (verify-at-outline)',
    _verdict_bullet('contradicted', 'yes', 'refuted and the spec now reflects it'),
    '- HYPOTHESIS: blocking clause — confirm/refute at `a.py` § `f` (verify-at-outline)',
    _verdict_bullet('contradicted', 'no', 'refuted and not yet re-scoped'),
    '- HYPOTHESIS: malformed clause — confirm/refute at `a.py` § `f` (verify-at-outline)',
    '  - verdict: contradicted | checked_at: nothexvalue | by: x/y | rescoped: no | evidence: bad sha',
]

_MALFORMED_LINE = _ADMISSION_CLAIMS[-1].strip()


class TestCorpusVerdictsAdmissionTable:
    """One passing control per row of the admission table, plus its blocking pair."""

    def _rows(self, plan_context) -> dict:
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _ADMISSION_CLAIMS)
        result = cmd_corpus_verdicts(_VERDICTS_ARGS)
        assert result['status'] == 'success'
        assert result['claims_scanned'] == 6, 'the claim population did not materialize'
        return {row['claim_index']: row for row in result['claims']}

    def test_absent_field_yields_no_row_at_all(self, plan_context):
        rows = self._rows(plan_context)

        assert 0 not in rows, 'an unstamped claim must produce no verdict row'

    def test_corroborated_admits(self, plan_context):
        rows = self._rows(plan_context)

        assert rows[1]['verdict'] == 'corroborated'
        assert rows[1]['admits'] is True
        assert rows[1]['rescoped'] == 'n/a'

    def test_unverifiable_admits(self, plan_context):
        # ⛔ An unreached population is not a refutation.
        rows = self._rows(plan_context)

        assert rows[2]['verdict'] == 'unverifiable'
        assert rows[2]['admits'] is True

    def test_contradicted_with_rescoped_yes_admits(self, plan_context):
        rows = self._rows(plan_context)

        assert rows[3]['verdict'] == 'contradicted'
        assert rows[3]['rescoped'] == 'yes'
        assert rows[3]['admits'] is True

    def test_contradicted_with_rescoped_no_blocks(self, plan_context):
        # The ONE blocking settled state.
        rows = self._rows(plan_context)

        assert rows[4]['verdict'] == 'contradicted'
        assert rows[4]['rescoped'] == 'no'
        assert rows[4]['admits'] is False

    def test_malformed_blocks_and_is_quoted_never_dropped(self, plan_context):
        rows = self._rows(plan_context)

        assert rows[5]['verdict'] == 'indeterminate'
        assert rows[5]['admits'] is False
        assert rows[5]['line'] == _MALFORMED_LINE

    def test_an_unsettled_unreadable_section_contributes_one_blocking_row(self, plan_context):
        # The re-pointed control. This pins the BLOCKING property, not the
        # not-blocking one: a table-form section carries claim content the parser
        # cannot address, and before the parse-state split it contributed NO row,
        # so the prep-ready test passed it over an empty population.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', list(_TABLE_CLAIM_SECTION))

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['specs_scanned'] == 1, 'the fixture population did not materialize'
        assert result['claims_scanned'] == 0, 'a table-form section yields no addressable claim'
        assert result['count'] == 1, 'exactly one section-scoped row, never one per table line'
        row = result['claims'][0]
        assert row['verdict'] == 'indeterminate'
        assert row['admits'] is False
        assert row['scope'] == 'section'
        assert row['claim_index'] == -1
        assert row['synthesised'] is True, 'the row stands in for a verdict never written'
        assert result['blocking_count'] == 1

    def test_an_empty_or_absent_section_contributes_no_row_and_no_block(self, plan_context):
        # Matched negative control for the row above, both forms in ONE payload:
        # the block is therefore shown to be caused by unreadability SPECIFICALLY.
        # Without this pair the blocking assertion is equally consistent with a
        # parser that blocks every spec declaring no claims — which would make the
        # gate fire on the whole corpus.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-empty.md', list(_EMPTY_CLAIM_SECTION))
        _write_spec_without_claim_section(plan_context, 'PLAN-02-absent.md')

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['specs_scanned'] == 2, 'the fixture population did not materialize'
        assert result['count'] == 0
        assert result['blocking_count'] == 0
        assert result['unreadable_claim_section_count'] == 0
        assert result['unreadable_claim_sections'] == []

    def test_counts_ride_with_their_populations(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _ADMISSION_CLAIMS)

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['specs_total'] == 1
        assert result['specs_scanned'] == 1
        assert result['claims_scanned'] == 6
        assert result['count'] == 5
        assert result['blocking_count'] == 2

    def test_a_zero_count_states_which_zero_it_is(self, plan_context):
        # A corpus of real, unstamped specs — not an empty corpus.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['count'] == 0
        assert result['specs_scanned'] == 1
        assert result['claims_scanned'] == 1

    def test_should_report_an_unreadable_spec_rather_than_dropping_it(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        broken = _epic_dir(plan_context) / 'plans' / 'PLAN-01-broken.md'
        broken.parent.mkdir(parents=True, exist_ok=True)
        broken.write_bytes(b'\xff\xfe \xff')

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['unreadable'] == [{'spec': 'PLAN-01-broken.md', 'error': 'unreadable'}]
        assert result['specs_scanned'] == 0
        assert result['specs_total'] == 1

    def test_should_reject_invalid_slug(self, plan_context):
        result = cmd_corpus_verdicts(_variant(_VERDICTS_ARGS, slug='../evil'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_slug'


def _staleness_claim(checked_at: str = OTHER_SHA) -> list:
    """One claim carrying one stamped verdict, anchored at ``checked_at``.

    Built per call rather than hoisted as a constant because the anchor sha is
    the variable every staleness control turns on.
    """
    return [
        '- HYPOTHESIS: a clause — confirm/refute at `a.py` § `f` (verify-at-outline)',
        _verdict_bullet('corroborated', 'n/a', 'held', checked_at=checked_at),
    ]


class TestStalenessClassifier:
    """Unit controls on the PURE classifier — one per member of the vocabulary.

    No git, no worktree and no spec on disk: the classifier takes the resolved
    head, anchor, derivation status, declaration and tree difference, so every
    basis is reachable here unconditionally. ``verdict_unparsed`` is the one
    member the classifier cannot produce — it is the base row's seed, reachable
    only through a bullet that does not parse — so it is exercised at the payload
    level instead, and the coverage guard below states that split rather than
    leaving the member silently unexercised.
    """

    HEAD = '1234567890abcdef1234567890abcdef12345678'
    DECLARED = frozenset({'marketplace/bundles/plan-marshall/skills/plan-orchestrator/'})
    INSIDE = 'marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py'
    OUTSIDE = 'marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_sibling_collision.py'

    def test_the_case_population_covers_the_whole_vocabulary(self):
        # Non-vacuity guard, DERIVED rather than asserted: every member of the
        # published vocabulary must be exercised by this class or by the named
        # payload-level control, so a basis added to the module without a control
        # fails loudly instead of going unexercised.
        classifier_covered = {
            STALENESS_HEAD_UNCHANGED,
            STALENESS_SURFACE_UNCHANGED,
            STALENESS_SURFACE_TOUCHED,
            STALENESS_SURFACE_NOT_DECLARATIVE,
            STALENESS_DIFF_UNAVAILABLE,
        }
        payload_covered = {STALENESS_VERDICT_UNPARSED}

        assert classifier_covered | payload_covered == set(STALENESS_BASES), (
            f'{len(STALENESS_BASES)} basis value(s) in the vocabulary, '
            f'{len(classifier_covered | payload_covered)} exercised'
        )
        assert not classifier_covered & payload_covered, 'the two control populations must not overlap'

    def test_an_anchor_prefixing_head_settles_before_anything_else_is_consulted(self):
        # The difference below WOULD report the declared surface touched, and the
        # status WOULD be uncomparable — so this passing only on the short-circuit
        # is the whole point of supplying both.
        stale, basis, matched = classify_staleness(
            self.HEAD, self.HEAD[:7], SURFACE_PROSE, self.DECLARED, [self.INSIDE]
        )

        assert stale is False
        assert basis == STALENESS_HEAD_UNCHANGED
        assert matched == []

    def test_an_unreadable_head_never_reads_as_unchanged(self):
        # ``''`` is ``_current_head_sha``'s "could not be read". Nothing was
        # observed, so nothing is proven unchanged and the row falls through.
        stale, basis, _ = classify_staleness('', OTHER_SHA, SURFACE_DECLARATIVE, self.DECLARED, None)

        assert stale is True
        assert basis == STALENESS_DIFF_UNAVAILABLE

    @pytest.mark.parametrize(
        'derivation_status',
        sorted(SURFACE_INDETERMINATE_STATES),
        ids=sorted(SURFACE_INDETERMINATE_STATES),
    )
    def test_every_non_declarative_status_fails_closed(self, derivation_status):
        # Parametrized over the DECLARED indeterminate set rather than over a
        # hand-typed list, so a status added to the vocabulary is covered here
        # with no edit. The difference supplied is deliberately EMPTY: were the
        # fallback ever skipped, an empty difference would read as unchanged.
        stale, basis, matched = classify_staleness(self.HEAD, OTHER_SHA, derivation_status, frozenset(), [])

        assert stale is True
        assert basis == STALENESS_SURFACE_NOT_DECLARATIVE
        assert matched == []

    def test_a_declarative_status_is_the_matched_positive_control(self):
        # Pairs with the parametrization above: the fail-closed branch is status-
        # scoped, not blanket, so a `declarative` spec still reaches the content
        # comparison and can come back unchanged.
        stale, basis, _ = classify_staleness(self.HEAD, OTHER_SHA, SURFACE_DECLARATIVE, self.DECLARED, [self.OUTSIDE])

        assert stale is False
        assert basis == STALENESS_SURFACE_UNCHANGED

    def test_an_uncomputable_difference_is_not_an_empty_one(self):
        stale, basis, matched = classify_staleness(self.HEAD, OTHER_SHA, SURFACE_DECLARATIVE, self.DECLARED, None)

        assert stale is True
        assert basis == STALENESS_DIFF_UNAVAILABLE
        assert matched == []

    def test_an_empty_difference_is_a_checked_negative(self):
        # The matched control for the row above: the SAME inputs with a real,
        # measured empty difference resolve the opposite way, so ``None`` is
        # shown to be read as "not compared" rather than as "nothing changed".
        stale, basis, _ = classify_staleness(self.HEAD, OTHER_SHA, SURFACE_DECLARATIVE, self.DECLARED, [])

        assert stale is False
        assert basis == STALENESS_SURFACE_UNCHANGED

    def test_a_touched_declaration_names_the_matched_paths_as_evidence(self):
        stale, basis, matched = classify_staleness(
            self.HEAD, OTHER_SHA, SURFACE_DECLARATIVE, self.DECLARED, [self.OUTSIDE, self.INSIDE]
        )

        assert stale is True
        assert basis == STALENESS_SURFACE_TOUCHED
        assert matched == [self.INSIDE], 'only the path inside the declaration substantiates the reading'

    @pytest.mark.parametrize(
        ('declaration', 'changed', 'expected_basis'),
        (
            ({'test/plan-marshall/**'}, ['test/plan-marshall/foo/bar.py'], STALENESS_SURFACE_TOUCHED),
            ({'test/plan-marshall/'}, ['test/plan-marshall/foo/bar.py'], STALENESS_SURFACE_TOUCHED),
            ({'test/plan-marshall/**'}, ['test/plan-marshall-other/bar.py'], STALENESS_SURFACE_UNCHANGED),
            ({'*.py'}, ['test/plan-marshall/foo.py'], STALENESS_SURFACE_UNCHANGED),
        ),
        ids=['recursive-glob', 'directory', 'no-slash-boundary', 'filename-glob-never-contains'],
    )
    def test_containment_matching_straddles_the_boundary(self, declaration, changed, expected_basis):
        # The containment rule is shared with the declaration-currency surface, so
        # the controls straddle it in BOTH directions: a glob and a directory that
        # DO contain, and the two near-misses that must not — a bare prefix with no
        # `/` boundary, and a filename glob that never contains across directories.
        _, basis, _ = classify_staleness(self.HEAD, OTHER_SHA, SURFACE_DECLARATIVE, declaration, changed)

        assert basis == expected_basis


class TestVerdictStaleness:
    """``stale`` is derived from the spec's DECLARED surface, not from HEAD alone.

    ALL THREE git seams are stubbed rather than read live. ``_current_head_sha``
    yields ``''`` whenever git cannot be read, the anchor resolution and the tree
    difference would otherwise depend on whichever checkout the suite happens to
    run in — so an assertion guarded on any of them silently does not run in some
    environments while the test still passes green having asserted nothing.
    Stubbing all three makes every assertion below unconditional.
    """

    STUB_HEAD = '1234567890abcdef1234567890abcdef12345678'
    #: A real repo path the fixture spec DECLARES, and a real one it does not —
    #: so every negative control is a non-empty difference that simply misses the
    #: declaration, never an empty one.
    DECLARED_PATH = SHARED_PATH
    UNDECLARED_PATH = OTHER_PATH

    def _stub_git(self, monkeypatch, changed_paths):
        monkeypatch.setattr(_orch, '_git_read', lambda operation: (self.STUB_HEAD, ''))
        monkeypatch.setattr(_orch, '_git_tree_diff', lambda base, head: changed_paths)
        # A fixture anchor that genuinely abbreviates STUB_HEAD resolves TO it,
        # exactly as a real HEAD abbreviation would; every other fixture anchor
        # (OTHER_SHA, SHA — arbitrary, not real git objects) is treated as already
        # resolved, so the stub reaches `_git_tree_diff` unchanged as it did before
        # the caller-side resolution step existed.
        monkeypatch.setattr(
            _orch, '_resolve_anchor_sha', lambda anchor: self.STUB_HEAD if self.STUB_HEAD.startswith(anchor) else anchor
        )

    def _declarative_spec(self, plan_context, checked_at: str = OTHER_SHA) -> Path:
        _write_status(plan_context, [_row('PLAN-01')])
        return _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            _staleness_claim(checked_at),
            surface_lines=_surface(self.DECLARED_PATH),
        )

    def test_an_unrelated_commit_leaves_an_untouched_surface_not_stale(self, plan_context, monkeypatch):
        # The motivating case. HEAD advanced and the anchor no longer prefixes it,
        # but nothing the spec declares is in the difference — the shape a sibling
        # epic's ``.plan/orchestrator/**`` commit produces. The retired raw-HEAD
        # expression reported ``stale: True`` here for every row in the corpus.
        self._stub_git(monkeypatch, [self.UNDECLARED_PATH])
        self._declarative_spec(plan_context)

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)
        row = result['claims'][0]

        assert result['head_sha'] == self.STUB_HEAD
        assert row['stale'] is False
        assert row['staleness_basis'] == STALENESS_SURFACE_UNCHANGED
        assert row['staleness_matched_paths'] == ''
        assert row['admits'] is True

    def test_a_commit_touching_the_declared_surface_is_stale_yet_still_admits(self, plan_context, monkeypatch):
        # Matched positive control: the SAME spec and the SAME HEAD advance, with
        # only the CONTENT of the difference changed — so the pair isolates the
        # derivation rather than the advance. Staleness is REPORTED, never promoted.
        self._stub_git(monkeypatch, [self.UNDECLARED_PATH, self.DECLARED_PATH])
        self._declarative_spec(plan_context)

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)
        row = result['claims'][0]

        assert row['stale'] is True
        assert row['staleness_basis'] == STALENESS_SURFACE_TOUCHED
        assert row['staleness_matched_paths'] == self.DECLARED_PATH, 'the row must name its own evidence'
        assert row['admits'] is True
        assert result['blocking_count'] == 0, 'staleness must not reach the admission outcome'

    def test_a_verdict_whose_sha_prefixes_head_is_not_stale(self, plan_context, monkeypatch):
        # The anchor names the tree HEAD points at, so the answer is settled before
        # the declaration or the difference is consulted — the stub below reports
        # the declared path as touched, and would flip this row if it were read.
        self._stub_git(monkeypatch, [self.DECLARED_PATH])
        self._declarative_spec(plan_context, checked_at=self.STUB_HEAD[:7])

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)
        row = result['claims'][0]

        assert result['head_sha'] == self.STUB_HEAD
        assert row['stale'] is False
        assert row['staleness_basis'] == STALENESS_HEAD_UNCHANGED
        assert row['admits'] is True

    def test_a_spec_with_no_comparable_surface_fails_closed(self, plan_context, monkeypatch):
        # The fixture default surface declares ``a.py``, which carries no ``/``
        # segment and resolves to no entry — a ``prose`` derivation status. Nothing
        # is comparable, so the row fails CLOSED rather than reading as unchanged
        # off a difference that missed a declaration it never had.
        self._stub_git(monkeypatch, [self.UNDECLARED_PATH])
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _staleness_claim())

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)
        row = result['claims'][0]

        assert row['stale'] is True
        assert row['staleness_basis'] == STALENESS_SURFACE_NOT_DECLARATIVE
        assert row['staleness_matched_paths'] == ''
        assert row['admits'] is True

    def test_an_unanswerable_tree_diff_fails_closed(self, plan_context, monkeypatch):
        # ``None`` is the diff seam's "could not answer" — an anchor git can no
        # longer resolve, or a git failure. An empty difference read off a failed
        # command would be indistinguishable from a checked zero.
        self._stub_git(monkeypatch, None)
        self._declarative_spec(plan_context)

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)
        row = result['claims'][0]

        assert row['stale'] is True
        assert row['staleness_basis'] == STALENESS_DIFF_UNAVAILABLE
        assert row['admits'] is True

    def test_an_unparsed_row_publishes_a_basis_rather_than_a_bare_boolean(self, plan_context, monkeypatch):
        # The one basis the classifier cannot produce: the base row's seed. Without
        # it an indeterminate row's ``stale: false`` would be byte-identical to a
        # checked negative, which is the bare boolean this field replaces.
        self._stub_git(monkeypatch, [self.DECLARED_PATH])
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            [
                '- HYPOTHESIS: malformed clause — confirm/refute at `a.py` § `f` (verify-at-outline)',
                # ``_MALFORMED_LINE`` is the line AS THE PARSER RECORDS IT, so it
                # already carries its own ``- `` marker and only its indentation
                # was stripped. Prefixing a second marker wrote ``  - - verdict:
                # …``, whose bullet TEXT then began with ``- `` instead of
                # ``verdict:`` — so the claim bound no verdict bullet at all, read
                # as unstamped, and contributed no row. The arm then indexed an
                # empty list rather than exercising the basis it names.
                f'  {_MALFORMED_LINE}',
            ],
            surface_lines=_surface(self.DECLARED_PATH),
        )

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['claims'], 'the unparsed claim produced no row at all'
        row = result['claims'][0]

        assert row['verdict'] == 'indeterminate'
        assert row['stale'] is False
        assert row['staleness_basis'] == STALENESS_VERDICT_UNPARSED
        assert row['admits'] is False, 'an unparsed bullet still blocks on its own account'

    def test_the_tree_diff_is_issued_at_most_once_per_distinct_anchor(self, plan_context, monkeypatch):
        # ``cmd_corpus_verdicts`` walks every spec times every claim, so an
        # unmemoized derivation would issue one subprocess per ROW. Three specs
        # share one anchor and a fourth carries another: four rows, two calls.
        calls: list = []

        def _record(base: str, head: str):
            calls.append(base)
            return [self.UNDECLARED_PATH]

        monkeypatch.setattr(_orch, '_git_read', lambda operation: (self.STUB_HEAD, ''))
        monkeypatch.setattr(_orch, '_git_tree_diff', _record)
        monkeypatch.setattr(_orch, '_resolve_anchor_sha', lambda anchor: anchor)
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02'), _row('PLAN-03')])
        for name in ('PLAN-01-alpha.md', 'PLAN-02-beta.md'):
            _write_spec(
                plan_context,
                name,
                [*_staleness_claim(OTHER_SHA), *_staleness_claim(OTHER_SHA)],
                surface_lines=_surface(self.DECLARED_PATH),
            )
        _write_spec(
            plan_context,
            'PLAN-03-gamma.md',
            _staleness_claim(SHA),
            surface_lines=_surface(self.DECLARED_PATH),
        )

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['count'] == 5, 'the row population did not materialize'
        assert sorted(set(calls)) == sorted({OTHER_SHA, SHA})
        assert len(calls) == 2, f'one diff per DISTINCT anchor, got {len(calls)} for 5 rows'


class TestStalenessDisclosure:
    """The payload-level disclosure: whole-vocabulary tally, stale count, authority."""

    STUB_HEAD = TestVerdictStaleness.STUB_HEAD

    def _payload(self, plan_context, monkeypatch) -> Any:
        monkeypatch.setattr(_orch, '_git_read', lambda operation: (self.STUB_HEAD, ''))
        monkeypatch.setattr(_orch, '_git_tree_diff', lambda base, head: [SHARED_PATH])
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        # One declarative spec whose surface the difference touches, and one prose
        # spec that fails closed — two different bases in one payload, so the tally
        # is exercised over a real distribution rather than a single-valued one.
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            _staleness_claim(),
            surface_lines=_surface(SHARED_PATH),
        )
        _write_spec(plan_context, 'PLAN-02-beta.md', _staleness_claim())
        return cmd_corpus_verdicts(_VERDICTS_ARGS)

    def test_the_tally_spans_the_whole_vocabulary_with_stated_zeros(self, plan_context, monkeypatch):
        result = self._payload(plan_context, monkeypatch)

        assert [row['staleness_basis'] for row in result['staleness_basis_tally']] == list(STALENESS_BASES)
        zero_bases = {row['staleness_basis'] for row in result['staleness_basis_tally'] if row['count'] == 0}
        assert zero_bases, 'the stated-zero property needs at least one unreached basis to be observable'
        assert STALENESS_HEAD_UNCHANGED in zero_bases

    def test_the_tally_counts_sum_to_the_row_population(self, plan_context, monkeypatch):
        result = self._payload(plan_context, monkeypatch)

        assert result['count'] == 2, 'the row population did not materialize'
        assert sum(row['count'] for row in result['staleness_basis_tally']) == result['count']

    def test_every_row_carries_a_basis_from_the_closed_vocabulary(self, plan_context, monkeypatch):
        result = self._payload(plan_context, monkeypatch)

        assert result['claims'], 'the row population did not materialize'
        for row in result['claims']:
            assert row['staleness_basis'] in STALENESS_BASES

    def test_stale_count_is_derived_from_the_rows(self, plan_context, monkeypatch):
        result = self._payload(plan_context, monkeypatch)

        assert result['stale_count'] == sum(1 for row in result['claims'] if row['stale'])
        assert result['stale_count'] == 2, 'both bases in this payload are stale-yielding ones'

    def test_each_tally_row_states_what_its_basis_establishes(self, plan_context, monkeypatch):
        # The detail map is keyed by token so the two cannot drift; asserting the
        # row carries a non-empty phrasing is what keeps an unkeyed basis loud.
        result = self._payload(plan_context, monkeypatch)

        for row in result['staleness_basis_tally']:
            assert row['detail'], f'{row["staleness_basis"]} publishes no detail'

    def test_the_payload_names_its_own_governing_authority(self, plan_context, monkeypatch):
        result = self._payload(plan_context, monkeypatch)

        assert 'ADR-019' in result['governing_authority']


# =============================================================================
# The parse rule — evidence is the remainder
# =============================================================================


class TestVerdictParseRule:
    def test_evidence_containing_the_separator_round_trips_byte_identically(self):
        """Negative control for a naive full split, at the emitter/parser pair."""
        evidence = 'left | middle | right'
        values = {
            'verdict': 'contradicted',
            'checked_at': SHA,
            'by': PRODUCER,
            'rescoped': 'no',
            'evidence': evidence,
        }

        parsed = parse_verdict_text(format_verdict_line(values))

        assert parsed is not None
        assert parsed['evidence'] == evidence
        assert parsed == values

    def test_evidence_containing_the_separator_survives_the_disk_round_trip(self, plan_context):
        evidence = 'left | middle | right'
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            ['- HYPOTHESIS: a clause — confirm/refute at `a.py` § `f` (verify-at-outline)'],
        )

        cmd_corpus_set_verdict(
            _set_verdict_args('PLAN-01', 0, verdict='contradicted', rescoped='no', evidence=evidence)
        )
        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['claims'][0]['evidence'] == evidence

    def test_the_key_order_is_fixed(self):
        assert VERDICT_KEYS == ('verdict', 'checked_at', 'by', 'rescoped', 'evidence')

    def test_a_reordered_line_does_not_parse(self):
        reordered = VERDICT_SEPARATOR.join(
            (f'checked_at: {SHA}', 'verdict: corroborated', f'by: {PRODUCER}', 'rescoped: n/a', 'evidence: x')
        )

        assert parse_verdict_text(reordered) is None

    def test_a_verdict_outside_the_closed_set_does_not_parse(self):
        line = VERDICT_SEPARATOR.join(
            ('verdict: probably', f'checked_at: {SHA}', f'by: {PRODUCER}', 'rescoped: n/a', 'evidence: x')
        )

        assert parse_verdict_text(line) is None
        assert 'probably' not in VERDICT_VALUES

    def test_rescoped_no_on_a_non_refutation_does_not_parse(self):
        line = VERDICT_SEPARATOR.join(
            ('verdict: corroborated', f'checked_at: {SHA}', f'by: {PRODUCER}', 'rescoped: no', 'evidence: x')
        )

        assert parse_verdict_text(line) is None
        assert 'no' in RESCOPED_VALUES, 'the value is legal — only this COMBINATION is not'


# =============================================================================
# corpus set-verdict — the single write action
# =============================================================================

_ONE_CLAIM = ['- HYPOTHESIS: a clause — confirm/refute at `a.py` § `f` (verify-at-outline)']

_TWO_CLAIMS = [
    '- HYPOTHESIS: first clause — confirm/refute at `a.py` § `f` (verify-at-outline)',
    '- HYPOTHESIS: second clause — confirm/refute at `b.py` § `g` (verify-at-outline)',
]


class TestCorpusSetVerdict:
    def test_should_stamp_a_nested_bullet_under_the_addressed_claim(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        spec = _write_spec(plan_context, 'PLAN-01-alpha.md', _ONE_CLAIM)

        result = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0))

        assert result['status'] == 'success'
        assert result['operation'] == 'corpus-set-verdict'
        assert result['replaced'] is False
        assert result['claims_total'] == 1
        text = spec.read_text(encoding='utf-8')
        assert '  - verdict: corroborated' in text
        assert text.index(_ONE_CLAIM[0]) < text.index('  - verdict:')

    def test_should_bind_the_verdict_by_nesting_not_by_ordinal_position(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _TWO_CLAIMS)

        cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 1, evidence='second only'))
        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['count'] == 1
        assert result['claims'][0]['claim_index'] == 1
        assert result['claims'][0]['evidence'] == 'second only'

    def test_should_replace_an_existing_verdict_in_place(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        spec = _write_spec(plan_context, 'PLAN-01-alpha.md', _ONE_CLAIM)

        first = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0, evidence='first pass'))
        second = cmd_corpus_set_verdict(
            _set_verdict_args('PLAN-01', 0, verdict='contradicted', rescoped='no', evidence='second pass')
        )

        assert first['replaced'] is False
        assert second['replaced'] is True
        assert 'first pass' in second['previous_line']
        text = spec.read_text(encoding='utf-8')
        assert text.count('- verdict:') == 1, 'a claim must never carry two verdicts'
        assert 'first pass' not in text
        assert 'second pass' in text

    def test_should_be_idempotent_on_an_identical_restamp(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        spec = _write_spec(plan_context, 'PLAN-01-alpha.md', _ONE_CLAIM)

        cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0))
        after_first = spec.read_bytes()
        cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0))

        assert spec.read_bytes() == after_first

    def test_should_preserve_the_trailing_newline(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        spec = _write_spec(plan_context, 'PLAN-01-alpha.md', _ONE_CLAIM)

        cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0))

        assert spec.read_text(encoding='utf-8').endswith('\n')

    def test_should_error_when_the_spec_is_absent(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _ONE_CLAIM)

        result = cmd_corpus_set_verdict(_set_verdict_args('PLAN-99', 0))

        assert result['status'] == 'error'
        assert result['error'] == 'spec_not_found'
        assert result['available_specs'] == ['PLAN-01-alpha.md']


class TestCorpusSetVerdictRejections:
    """Each rejection path rejects WITHOUT writing — asserted against the bytes."""

    def _spec(self, plan_context) -> Path:
        _write_status(plan_context, [_row('PLAN-01')])
        return _write_spec(plan_context, 'PLAN-01-alpha.md', _ONE_CLAIM)

    def test_should_reject_a_rescoped_verdict_combination_without_writing(self, plan_context):
        spec = self._spec(plan_context)
        before = spec.read_bytes()

        result = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0, verdict='corroborated', rescoped='no'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_rescoped_combination'
        assert spec.read_bytes() == before

    def test_should_reject_an_out_of_range_claim_index_without_appending(self, plan_context):
        spec = self._spec(plan_context)
        before = spec.read_bytes()

        result = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 7))

        assert result['status'] == 'error'
        assert result['error'] == 'claim_index_out_of_range'
        assert result['claims_total'] == 1
        # The refusal reports the state it observed and names its own remedy, so
        # a caller never has to re-derive why the ordinal was refused.
        assert result['claim_section_state'] == CLAIM_SECTION_PARSED
        assert '--section-scope' in result['recovery']
        assert spec.read_bytes() == before

    def test_should_reject_an_out_of_set_verdict_without_writing(self, plan_context):
        spec = self._spec(plan_context)
        before = spec.read_bytes()

        result = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0, verdict='probably'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_verdict'
        assert spec.read_bytes() == before

    def test_should_reject_an_out_of_set_rescoped_without_writing(self, plan_context):
        spec = self._spec(plan_context)
        before = spec.read_bytes()

        result = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0, verdict='contradicted', rescoped='maybe'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_rescoped'
        assert spec.read_bytes() == before

    def test_should_reject_a_non_hex_checked_at_without_writing(self, plan_context):
        spec = self._spec(plan_context)
        before = spec.read_bytes()

        result = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0, checked_at='HEAD'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_checked_at'
        assert spec.read_bytes() == before

    def test_should_reject_empty_evidence_without_writing(self, plan_context):
        spec = self._spec(plan_context)
        before = spec.read_bytes()

        result = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0, evidence='   '))

        assert result['status'] == 'error'
        assert result['error'] == 'wrong_parameters'
        assert spec.read_bytes() == before

    def test_should_accept_the_legal_counterpart_of_each_rejection(self, plan_context):
        """Negative control: the rejections are combination-scoped, not blanket."""
        spec = self._spec(plan_context)
        before = spec.read_bytes()

        result = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0, verdict='contradicted', rescoped='no'))

        assert result['status'] == 'success'
        assert spec.read_bytes() != before


# =============================================================================
# Claim-section parse coverage — the four-state discrimination and its reporting
# =============================================================================
#
# ``_parse_claims`` returned an empty list for two structurally different
# documents: a spec with no ``## Claim Labels`` section, and a spec whose section
# is present but authored as a table or as prose. Only the first is a legitimate
# empty population. The controls below pin the discrimination at the unit seam,
# its reporting on the ``corpus verdicts`` payload, and the section-scoped write
# that recovers a spec the parser cannot read — each count stated beside the
# population it was computed over.

#: The parse-state cases, each an ``(expected_state, claim_lines)`` pair. The
#: population is published so the coverage guard below can DERIVE which members
#: of the vocabulary it exercises rather than asserting a hand-typed count.
_PARSE_STATE_CASES = (
    (CLAIM_SECTION_PARSED, [_DEFAULT_CLAIM]),
    (CLAIM_SECTION_EMPTY, list(_EMPTY_CLAIM_SECTION)),
    (CLAIM_SECTION_EMPTY, list(_FENCED_ONLY_CLAIM_SECTION)),
    (CLAIM_SECTION_UNREADABLE, list(_TABLE_CLAIM_SECTION)),
    (CLAIM_SECTION_UNREADABLE, list(_PROSE_CLAIM_SECTION)),
)

_PARSE_STATE_IDS = ('parsed', 'empty', 'empty-fenced-only', 'unreadable-table', 'unreadable-prose')


class TestClaimSectionStateDiscrimination:
    """Unit controls on ``_parse_claim_section``, one per authoring form."""

    def test_the_case_population_covers_the_whole_vocabulary(self):
        # Non-vacuity guard, derived rather than asserted: the parametrized cases
        # plus the separately-built absent case must cover EVERY member of the
        # vocabulary, so a state added to the module without a control here fails
        # loudly instead of going unexercised.
        covered = {state for state, _ in _PARSE_STATE_CASES} | {CLAIM_SECTION_ABSENT}

        assert len(_PARSE_STATE_CASES) == len(_PARSE_STATE_IDS)
        assert covered == set(CLAIM_SECTION_STATES), (
            f'{len(CLAIM_SECTION_STATES)} state(s) in the vocabulary, {len(covered)} exercised'
        )

    @pytest.mark.parametrize(('expected_state', 'claim_lines'), _PARSE_STATE_CASES, ids=_PARSE_STATE_IDS)
    def test_each_authoring_form_resolves_to_its_own_state(self, expected_state, claim_lines):
        lines = _spec_text(claim_lines).splitlines()

        section = parse_claim_section(lines)

        assert section['state'] == expected_state

    def test_a_missing_heading_resolves_to_absent_not_to_empty(self):
        lines = _spec_text_without_claim_section().splitlines()

        section = parse_claim_section(lines)

        assert section['state'] == CLAIM_SECTION_ABSENT
        assert section['claims'] == []
        assert section['body_start'] == -1, 'an absent section offers no insertion point'

    def test_an_all_fenced_body_is_empty_because_a_fenced_bullet_is_never_a_claim(self):
        # The conservative rule stated in the parser's docstring, pinned: the
        # fenced bullet IS in the document, so ``empty`` here is the rule holding
        # rather than the scan failing to reach the body.
        text = _spec_text(list(_FENCED_ONLY_CLAIM_SECTION))

        section = parse_claim_section(text.splitlines())

        assert section['state'] == CLAIM_SECTION_EMPTY
        assert '- OBSERVED: an illustrative claim' in text

    def test_an_unreadable_section_quotes_its_first_body_line(self):
        lines = _spec_text(list(_TABLE_CLAIM_SECTION)).splitlines()

        section = parse_claim_section(lines)

        assert section['state'] == CLAIM_SECTION_UNREADABLE
        assert section['first_line'] == _TABLE_CLAIM_SECTION[0]

    def test_a_top_level_verdict_bullet_is_the_section_verdict_not_a_claim(self):
        bullet = _section_verdict_bullet()
        lines = _spec_text([bullet, *_TWO_CLAIMS]).splitlines()

        section = parse_claim_section(lines)

        assert section['section_verdict_line'] >= 0
        assert section['section_verdict_text'] == bullet.removeprefix('- ')
        assert [claim['text'] for claim in section['claims']] == [line.removeprefix('- ') for line in _TWO_CLAIMS]


class TestCorpusVerdictsClaimSectionReporting:
    """The three readings ride the payload beside ``specs_scanned``."""

    def _payload(self, plan_context) -> dict:
        _write_status(
            plan_context,
            [_row('PLAN-01'), _row('PLAN-02'), _row('PLAN-03'), _row('PLAN-04')],
        )
        _write_spec_without_claim_section(plan_context, 'PLAN-01-absent.md')
        _write_spec(plan_context, 'PLAN-02-empty.md', list(_EMPTY_CLAIM_SECTION))
        _write_spec(plan_context, 'PLAN-03-unreadable.md', list(_TABLE_CLAIM_SECTION))
        _write_spec(plan_context, 'PLAN-04-parsed.md', list(_ONE_CLAIM))
        result: dict = cmd_corpus_verdicts(_VERDICTS_ARGS)
        assert result['status'] == 'success'
        assert result['specs_scanned'] == 4, 'the fixture population did not materialize'
        return result

    def test_the_tally_spans_the_whole_vocabulary_with_one_spec_per_state(self, plan_context):
        result = self._payload(plan_context)

        tally = {row['state']: row['count'] for row in result['claim_section_states']}

        assert [row['state'] for row in result['claim_section_states']] == list(CLAIM_SECTION_STATES), (
            'the tally is derived from the vocabulary, so its order and membership are total'
        )
        assert tally == dict.fromkeys(CLAIM_SECTION_STATES, 1)
        assert sum(tally.values()) == result['specs_scanned']

    def test_a_state_no_spec_is_in_reports_a_stated_zero(self, plan_context):
        # The whole point of deriving the tally from the vocabulary: an absent
        # state must publish 0, not vanish from the list and read as "unasked".
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-parsed.md', list(_ONE_CLAIM))

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)
        tally = {row['state']: row['count'] for row in result['claim_section_states']}

        assert result['specs_scanned'] == 1
        assert tally[CLAIM_SECTION_PARSED] == 1
        assert tally[CLAIM_SECTION_UNREADABLE] == 0
        assert set(tally) == set(CLAIM_SECTION_STATES)

    def test_only_the_unreadable_spec_is_named_with_its_offending_line(self, plan_context):
        result = self._payload(plan_context)

        assert result['unreadable_claim_section_count'] == 1
        assert result['unreadable_claim_sections'] == [
            {
                'spec': 'PLAN-03-unreadable.md',
                'first_line': _TABLE_CLAIM_SECTION[0],
                'section_verdict': 'absent',
            }
        ]

    def test_the_blocking_row_belongs_to_the_unreadable_spec_alone(self, plan_context):
        result = self._payload(plan_context)

        blocking = [row for row in result['claims'] if not row['admits']]

        assert result['blocking_count'] == 1
        assert [row['spec'] for row in blocking] == ['PLAN-03-unreadable.md']
        assert result['claims_scanned'] == 1, 'only the parsed spec contributes a claim'

    def test_a_claim_scoped_row_still_carries_its_own_scope_and_ordinal(self, plan_context):
        # The new key is TOTAL over the payload, so a claim row is readable by the
        # same test a section row is — no consumer has to special-case its absence.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _ONE_CLAIM)
        cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0))

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['count'] == 1
        assert result['claims'][0]['scope'] == 'claim'
        assert result['claims'][0]['claim_index'] == 0
        assert result['claims'][0]['synthesised'] is False


class TestSectionScopedStamp:
    """``--section-scope``: the write-side recovery address for an unread section."""

    def _unreadable_spec(self, plan_context) -> Path:
        _write_status(plan_context, [_row('PLAN-01')])
        return _write_spec(plan_context, 'PLAN-01-alpha.md', list(_TABLE_CLAIM_SECTION))

    def test_should_stamp_a_top_level_bullet_and_clear_the_block(self, plan_context):
        spec = self._unreadable_spec(plan_context)

        stamped = cmd_corpus_set_verdict(_section_scope_args('PLAN-01'))
        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert stamped['status'] == 'success'
        assert stamped['scope'] == 'section'
        assert stamped['claim_index'] == -1
        assert stamped['claim_section_state'] == CLAIM_SECTION_UNREADABLE
        assert stamped['replaced'] is False
        # The recovery CLEARS the block rather than merely writing a bullet.
        assert result['count'] == 1
        assert result['blocking_count'] == 0
        row = result['claims'][0]
        assert row['scope'] == 'section'
        assert row['claim_index'] == -1
        assert row['admits'] is True
        assert row['synthesised'] is False
        for key in VERDICT_KEYS:
            assert row[key], f'{key} did not survive the section-scoped round trip'
        assert result['unreadable_claim_sections'][0]['section_verdict'] == 'present'
        assert spec.read_text(encoding='utf-8').count('- verdict:') == 1

    def test_should_leave_the_claim_prose_byte_identical(self, plan_context):
        # "Recovered without re-authoring the prose", pinned on the DISK rather
        # than on the return envelope: every original body line survives verbatim.
        spec = self._unreadable_spec(plan_context)
        before = spec.read_text(encoding='utf-8')

        cmd_corpus_set_verdict(_section_scope_args('PLAN-01'))

        after = spec.read_text(encoding='utf-8')
        for line in _TABLE_CLAIM_SECTION:
            assert line in after
        assert after.endswith('\n')
        assert len(after.splitlines()) == len(before.splitlines()) + 1

    def test_should_replace_an_existing_section_verdict_in_place(self, plan_context):
        spec = self._unreadable_spec(plan_context)

        first = cmd_corpus_set_verdict(_section_scope_args('PLAN-01', evidence='first pass'))
        second = cmd_corpus_set_verdict(
            _section_scope_args('PLAN-01', verdict='contradicted', rescoped='no', evidence='second pass')
        )

        assert first['replaced'] is False
        assert second['replaced'] is True
        assert 'first pass' in second['previous_line']
        text = spec.read_text(encoding='utf-8')
        assert text.count('- verdict:') == 1, 'a section must never carry two verdicts'
        assert 'first pass' not in text

    def test_should_be_idempotent_on_an_identical_restamp(self, plan_context):
        spec = self._unreadable_spec(plan_context)

        cmd_corpus_set_verdict(_section_scope_args('PLAN-01'))
        after_first = spec.read_bytes()
        cmd_corpus_set_verdict(_section_scope_args('PLAN-01'))

        assert spec.read_bytes() == after_first

    @pytest.mark.parametrize(
        ('claim_lines', 'expected_state'),
        ((list(_EMPTY_CLAIM_SECTION), CLAIM_SECTION_EMPTY), (list(_ONE_CLAIM), CLAIM_SECTION_PARSED)),
        ids=['empty', 'parsed'],
    )
    def test_should_refuse_a_readable_section_without_writing(self, plan_context, claim_lines, expected_state):
        _write_status(plan_context, [_row('PLAN-01')])
        spec = _write_spec(plan_context, 'PLAN-01-alpha.md', claim_lines)
        before = spec.read_bytes()

        result = cmd_corpus_set_verdict(_section_scope_args('PLAN-01'))

        assert result['status'] == 'error'
        assert result['error'] == 'section_scope_not_applicable'
        assert result['claim_section_state'] == expected_state
        assert spec.read_bytes() == before

    def test_should_refuse_an_absent_section_without_writing(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        spec = _write_spec_without_claim_section(plan_context, 'PLAN-01-alpha.md')
        before = spec.read_bytes()

        result = cmd_corpus_set_verdict(_section_scope_args('PLAN-01'))

        assert result['status'] == 'error'
        assert result['error'] == 'claim_section_absent'
        assert result['claim_section_state'] == CLAIM_SECTION_ABSENT
        assert spec.read_bytes() == before


class TestSetVerdictAddressingModes:
    """The two addressing modes are mutually exclusive AND one is required."""

    _BASE = (
        'corpus',
        'set-verdict',
        '--slug',
        SLUG,
        '--plan',
        'PLAN-01',
        '--verdict',
        'corroborated',
        '--checked-at',
        SHA,
        '--by',
        PRODUCER,
        '--rescoped',
        'n/a',
        '--evidence',
        'holds at this sha',
    )

    def test_argparse_refuses_both_addressing_modes(self):
        parser = build_arg_parser()

        with pytest.raises(SystemExit):
            parser.parse_args([*self._BASE, '--claim-index', '0', '--section-scope'])

    def test_argparse_refuses_neither_addressing_mode(self):
        parser = build_arg_parser()

        with pytest.raises(SystemExit):
            parser.parse_args(list(self._BASE))

    def test_argparse_accepts_each_addressing_mode_on_its_own(self):
        # Matched positive control: the pair is EXCLUSIVE, not disabled — without
        # this both refusals above are equally consistent with a broken parser.
        parser = build_arg_parser()

        by_index = parser.parse_args([*self._BASE, '--claim-index', '0'])
        by_section = parser.parse_args([*self._BASE, '--section-scope'])

        assert by_index.claim_index == 0
        assert by_index.section_scope is False
        assert by_section.claim_index is None
        assert by_section.section_scope is True

    def test_a_section_verdict_does_not_shift_the_claim_ordinals(self, plan_context):
        # The section verdict is excluded from ``claims[]``, so the ordinal a
        # caller already holds keeps addressing the same bullet. Asserted against
        # a hand-authored section verdict, since the tool refuses to write one
        # onto a parsed section.
        _write_status(plan_context, [_row('PLAN-01')])
        spec = _write_spec(plan_context, 'PLAN-01-alpha.md', [_section_verdict_bullet(), *_TWO_CLAIMS])

        stamped = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 1, evidence='second only'))

        assert stamped['status'] == 'success'
        assert stamped['claims_total'] == 2, 'the section verdict was counted as a claim'
        assert stamped['claim_index'] == 1
        assert stamped['scope'] == 'claim'
        text = spec.read_text(encoding='utf-8')
        assert text.index('second only') > text.index(_TWO_CLAIMS[1])


# =============================================================================
# corpus cross-check — the cross-ledger duplication arm
# =============================================================================
#
# The arm a single ledger structurally CANNOT perform: a duplicate held in
# another epic's ledger, or in a launched plan's own ledger, is invisible to
# this epic's ``plans[]`` queue. Three candidate populations are therefore
# scanned — sibling epics (active AND archived), the live plan set, and this
# epic's own corpus — and each is named in the payload so a zero states which
# zero it is.
#
# Both collision classes carry a matched pair. The positives are seeded
# duplicates (a live plan launched from one of these specs, a sibling spec
# citing one, a shared declared surface); the negatives are legitimate
# near-misses that must stay silent — two documents citing the same LESSON
# (a shared reference that is not an origin pointer), a description-sourced
# plan with no traceable origin, two real-but-disjoint surfaces, and the same
# path cited as background prose rather than declared as a surface.


class TestCorpusCrossCheckPopulation:
    def test_should_name_all_three_scanned_populations(self, plan_context):
        """Non-empty-population guard: each candidate source must materialize."""
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        _write_spec(plan_context, 'PLAN-02-beta.md')
        _write_spec(plan_context, 'PLAN-77-sibling.md', epic_dir=_epic_dir(plan_context, SIBLING_SLUG))
        _write_live_plan(plan_context, LIVE_PLAN_ID)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['status'] == 'success'
        assert result['operation'] == 'corpus-cross-check'
        assert result['specs_total'] == 2, 'the own corpus did not materialize'
        assert result['specs_scanned'] == 2
        assert result['epics_scanned'] == 1, 'the sibling epic did not materialize'
        assert result['plans_scanned'] == 1, 'the live plan did not materialize'
        assert result['candidates_scanned'] == 2

    def test_should_ride_every_count_beside_its_population(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        for count_field, population_field in (
            ('source_origin_match_count', 'candidates_scanned'),
            ('file_overlap_match_count', 'candidates_scanned'),
            ('unreadable_count', 'specs_total'),
        ):
            assert count_field in result
            assert population_field in result
        for population_field in ('epics_scanned', 'plans_scanned', 'specs_scanned'):
            assert population_field in result

    def test_a_zero_count_states_which_zero_it_is(self, plan_context):
        # Every population is REAL and non-empty — an empty corpus, an epic with
        # no siblings, or no live plans would report the same zeros vacuously.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(
            plan_context,
            'PLAN-77-sibling.md',
            epic_dir=_epic_dir(plan_context, SIBLING_SLUG),
            surface_lines=_surface(OTHER_PATH),
        )
        _write_live_plan(
            plan_context,
            LIVE_PLAN_ID,
            source_id=_pointer('PLAN-99-elsewhere.md', slug='some-other-epic'),
            affected_files=[OTHER_PATH],
        )

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['source_origin_match_count'] == 0
        assert result['file_overlap_match_count'] == 0
        assert result['unreadable_count'] == 0
        assert result['collision_detected'] is False
        assert result['specs_scanned'] == 1
        assert result['epics_scanned'] == 1
        assert result['plans_scanned'] == 1
        assert result['candidates_scanned'] == 2

    def test_should_error_when_the_epic_has_no_store_tree(self, plan_context):
        result = cmd_corpus_cross_check(_variant(_CROSS_CHECK_ARGS, slug='absent-corpus-epic'))

        assert result['status'] == 'error'
        assert result['error'] == 'not_found'

    def test_should_reject_invalid_slug(self, plan_context):
        result = cmd_corpus_cross_check(_variant(_CROSS_CHECK_ARGS, slug='../evil'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_slug'


class TestCrossCheckSourceOriginClass:
    """Collision class one — a shared spec-pointer origin. Matched pair."""

    def test_should_match_a_live_plan_launched_from_this_epics_spec(self, plan_context):
        # Positive control, CROSS-LEDGER: the duplicate this epic's own queue
        # structurally cannot see, because it is recorded in the plan's ledger.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        _write_live_plan(plan_context, LIVE_PLAN_ID, source_id=_pointer('PLAN-01-alpha.md'))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['source_origin_matches'] == [
            {
                'spec': 'PLAN-01-alpha.md',
                'candidate_kind': 'live_plan',
                'candidate': LIVE_PLAN_ID,
                'shared_origin': f'{SLUG}/plans/PLAN-01-alpha.md',
            }
        ]
        assert result['source_origin_match_count'] == 1
        assert result['collision_detected'] is True
        assert result['plans_scanned'] == 1

    def test_should_match_a_sibling_epic_spec_that_cites_this_epics_spec(self, plan_context):
        # Positive control, cross-EPIC.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        _write_spec(
            plan_context,
            'PLAN-77-sibling.md',
            epic_dir=_epic_dir(plan_context, SIBLING_SLUG),
            objective=f'Supersedes {_pointer("PLAN-01-alpha.md")} in full.',
        )

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['source_origin_match_count'] == 1
        row = result['source_origin_matches'][0]
        assert row['spec'] == 'PLAN-01-alpha.md'
        assert row['candidate_kind'] == 'sibling_epic_spec'
        assert row['candidate'] == f'{SIBLING_SLUG}/PLAN-77-sibling.md'
        assert row['shared_origin'] == f'{SLUG}/plans/PLAN-01-alpha.md'

    def test_should_see_an_archived_sibling_epic(self, plan_context):
        # An archived epic still holds work; closing it does not make its specs
        # invisible to the duplication check.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        _write_spec(
            plan_context,
            'PLAN-88-archived.md',
            epic_dir=_archived_epic_dir(plan_context, ARCHIVED_SLUG),
            objective=f'Already delivered by {_pointer("PLAN-01-alpha.md")}.',
        )

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['epics_scanned'] == 1
        assert result['source_origin_match_count'] == 1
        assert result['source_origin_matches'][0]['candidate'] == f'{ARCHIVED_SLUG}/PLAN-88-archived.md'

    def test_should_stay_silent_when_two_documents_merely_cite_the_same_lesson(self, plan_context):
        # Negative control: a REAL shared reference that is not an origin
        # pointer. The narrow pointer shape is the whole reason this stays a
        # near-miss instead of a match.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', objective=f'Grounded in {SHARED_LESSON}.')
        _write_spec(
            plan_context,
            'PLAN-77-sibling.md',
            epic_dir=_epic_dir(plan_context, SIBLING_SLUG),
            objective=f'Grounded in {SHARED_LESSON}.',
        )

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['source_origin_match_count'] == 0
        assert result['collision_detected'] is False
        assert result['candidates_scanned'] == 1, 'the candidate population must be non-empty'

    def test_should_stay_silent_for_a_live_plan_with_no_traceable_origin(self, plan_context):
        # Negative control on the cross-ledger arm: a description-sourced plan
        # carries no source_id, so it can never match on origin.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        _write_live_plan(plan_context, LIVE_PLAN_ID, source_id='')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['source_origin_match_count'] == 0
        assert result['plans_scanned'] == 1, 'the plan population must be non-empty'

    def test_should_not_match_a_spec_against_itself(self, plan_context):
        # Every spec carries its OWN pointer in its pointer set — deliberately,
        # so a candidate citing it matches. The self-exclusion is therefore the
        # only thing keeping a lone spec silent.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['source_origin_match_count'] == 0
        assert result['specs_scanned'] == 1


class TestCrossCheckFileOverlapClass:
    """Collision class two — an exact declared-surface overlap. Matched pair."""

    def test_should_match_a_live_plans_affected_files(self, plan_context):
        # Positive control, CROSS-LEDGER: the spec's declared surface against
        # the launched plan's references.json.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH, OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_matches'] == [
            {
                'spec': 'PLAN-01-alpha.md',
                'candidate_kind': 'live_plan',
                'candidate': LIVE_PLAN_ID,
                'overlap_count': 1,
                'overlap_weight': 1.0,
                'spec_intent': 'rewrite',
                'candidate_intent': 'rewrite',
                'shared_file_intents': f'{SHARED_PATH}=rewrite/rewrite',
                'overlapping_files': SHARED_PATH,
            }
        ]
        assert result['file_overlap_match_count'] == 1
        assert result['collision_detected'] is True

    def test_should_match_a_sibling_epic_specs_expected_surface(self, plan_context):
        # Positive control, cross-EPIC: spec surface against spec surface.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(
            plan_context,
            'PLAN-77-sibling.md',
            epic_dir=_epic_dir(plan_context, SIBLING_SLUG),
            surface_lines=_surface(SHARED_PATH, OTHER_PATH),
        )

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_match_count'] == 1
        row = result['file_overlap_matches'][0]
        assert row['candidate_kind'] == 'sibling_epic_spec'
        assert row['candidate'] == f'{SIBLING_SLUG}/PLAN-77-sibling.md'
        assert row['overlap_count'] == 1
        assert row['overlapping_files'] == SHARED_PATH

    def test_should_name_every_overlapping_file_never_a_bare_score(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH, OTHER_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH, SHARED_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        row = result['file_overlap_matches'][0]
        assert row['overlap_count'] == 2
        assert sorted(row['overlapping_files'].split(';')) == sorted([SHARED_PATH, OTHER_PATH])

    def test_should_match_within_this_epics_own_corpus(self, plan_context):
        # The within-corpus direction. Rows are emitted per (spec, candidate)
        # pair, so a surface shared by two of this epic's own specs is reported
        # from BOTH sides — the symmetry is the report shape, not a duplicate.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_surface(SHARED_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_match_count'] == 2
        assert {row['candidate_kind'] for row in result['file_overlap_matches']} == {'corpus_spec'}
        assert sorted((row['spec'], row['candidate']) for row in result['file_overlap_matches']) == [
            ('PLAN-01-alpha.md', 'PLAN-02-beta.md'),
            ('PLAN-02-beta.md', 'PLAN-01-alpha.md'),
        ]

    def test_should_stay_silent_for_disjoint_surfaces(self, plan_context):
        # Negative control: two REAL non-empty surfaces that do not intersect.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_match_count'] == 0
        assert result['collision_detected'] is False
        assert result['candidates_scanned'] == 1

    def test_should_ignore_a_path_cited_outside_the_expected_surface_section(self, plan_context):
        # Negative control on the SECTION boundary: the very same path, cited as
        # background prose in the objective rather than DECLARED as the surface.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            objective=f'Background reading: {SHARED_PATH} explains the seam.',
            surface_lines=_surface(OTHER_PATH),
        )
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_match_count'] == 0
        assert result['candidates_scanned'] == 1


class TestCrossCheckContainmentMatching:
    """Containment-aware overlap: a recursive glob or directory contains a path.

    Red-first guards for the disjointness-gate comparability fix: exact
    equality alone reads a glob claim and a file claim as disjoint, so the
    matcher learns the stated `/`-boundary containment rule with its
    deliberate non-matches pinned beside it.
    """

    CONTAINED_FILE = 'test/plan-marshall/plan-orchestrator/test_orchestrator_corpus.py'

    def test_should_match_a_recursive_glob_containing_a_file(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            surface_lines=_surface('test/plan-marshall/**'),
        )
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[self.CONTAINED_FILE])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_match_count'] == 1
        row = result['file_overlap_matches'][0]
        assert row['candidate_kind'] == 'live_plan'
        assert row['overlap_count'] == 1
        assert row['overlapping_files'] == self.CONTAINED_FILE

    def test_should_match_a_directory_containing_a_file(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            surface_lines=_surface('test/plan-marshall/'),
        )
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[self.CONTAINED_FILE])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_match_count'] == 1
        row = result['file_overlap_matches'][0]
        assert row['overlap_count'] == 1
        assert row['overlapping_files'] == self.CONTAINED_FILE

    def test_should_never_contain_through_a_filename_glob_without_slash(self):
        spec = {'name': 'spec', 'pointers': set(), 'paths': {'*.py'}}
        candidate = {'name': 'candidate', 'pointers': set(), 'paths': {'test/plan-marshall/foo.py'}}

        _, overlap_row = _orch._collision_rows(spec, candidate, 'live_plan')

        assert overlap_row is None

    def test_should_never_count_a_bare_prefix_without_slash_boundary(self):
        spec = {'name': 'spec', 'pointers': set(), 'paths': {'test/plan-marshall/**'}}
        candidate = {'name': 'candidate', 'pointers': set(), 'paths': {'test/plan-marshall-other/foo.py'}}

        _, overlap_row = _orch._collision_rows(spec, candidate, 'live_plan')

        assert overlap_row is None

    def test_should_stay_silent_for_a_glob_and_an_unrelated_surface(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            surface_lines=_surface('test/plan-marshall/**'),
        )
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_match_count'] == 0
        assert result['collision_detected'] is False


class TestCrossCheckLiveIndeterminatePopulation:
    """Named indeterminate live population: could-not-check never reads as clean.

    Red-first guards for the live-side comparability fix: a live plan with no
    ``affected_files`` declares no comparable surface, so the payload must name
    it in the indeterminate population and keep checked-and-clean apart from
    could-not-check — otherwise its zero overlap reads as a clean disjoint.
    """

    def test_should_report_an_unfootprinted_live_plan_as_indeterminate(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['live_indeterminate_plans'] == [LIVE_PLAN_ID]
        assert result['live_plans_indeterminate'] == 1
        assert result['live_could_not_check_count'] == 1
        assert result['live_plans_comparable'] == 0
        assert result['live_checked_and_clean_count'] == 0
        assert result['file_overlap_match_count'] == 0
        assert all(row['candidate'] != LIVE_PLAN_ID for row in result['file_overlap_matches'])

    def test_should_still_compare_a_footprinted_live_plan_normally(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_match_count'] == 1
        assert result['live_plans_comparable'] == 1
        assert result['live_could_not_check_count'] == 0
        assert result['live_indeterminate_plans'] == []
        assert result['live_checked_and_clean_count'] == 0


class TestCrossCheckUnreadable:
    """Report-never-skip, on BOTH sides of the comparison."""

    def test_should_report_an_unreadable_own_spec_without_aborting(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        broken = _epic_dir(plan_context) / 'plans' / 'PLAN-02-broken.md'
        broken.write_bytes(b'\xff\xfe not valid utf-8 \xff')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['status'] == 'success'
        assert result['unreadable'] == [{'spec': 'PLAN-02-broken.md', 'error': 'unreadable'}]
        assert result['unreadable_count'] == 1
        assert result['specs_total'] == 2
        assert result['specs_scanned'] == 1, 'the unreadable spec must not count as scanned'

    def test_should_report_an_unreadable_candidate_under_its_own_epic(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')
        broken = _epic_dir(plan_context, SIBLING_SLUG) / 'plans' / 'PLAN-77-broken.md'
        broken.parent.mkdir(parents=True, exist_ok=True)
        broken.write_bytes(b'\xff\xfe \xff')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['unreadable'] == [{'spec': f'{SIBLING_SLUG}/PLAN-77-broken.md', 'error': 'unreadable'}]
        assert result['unreadable_count'] == 1
        assert result['epics_scanned'] == 1, 'the epic itself was still scanned'
        assert result['candidates_scanned'] == 0, 'an unreadable candidate must not count as scanned'


class TestCrossCheckReadOnlyBoundary:
    def test_cross_check_leaves_every_scanned_tree_byte_identical(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(
            plan_context,
            'PLAN-77-sibling.md',
            epic_dir=_epic_dir(plan_context, SIBLING_SLUG),
            surface_lines=_surface(SHARED_PATH),
        )
        _write_live_plan(
            plan_context,
            LIVE_PLAN_ID,
            source_id=_pointer('PLAN-01-alpha.md'),
            affected_files=[SHARED_PATH],
        )
        root = Path(plan_context.fixture_dir)
        before = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert before, 'fixture tree did not materialize'

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        after = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert after == before
        assert result['collision_detected'] is True, (
            'the read-only claim must be proven on a scan that actually HIT — '
            'a scan finding nothing would leave the tree untouched vacuously'
        )


# =============================================================================
# corpus surfaces — the read the disjointness gate decides on
# =============================================================================
#
# The gate's input used to be a RENDERED table cell read by a human. These cases
# pin it as a parser decision with a published population, and — the part that
# matters most — pin the THIRD STATE: a declaration the parser cannot resolve
# must be distinguishable from one it resolved to nothing, and neither may read
# as disjoint.

#: A surface declaring a DIRECTORY and a RECURSIVE GLOB — the two shapes the
#: retired reader resolved to ZERO paths, which is what made a spec declaring
#: them invisible to the overlap matcher and its silence read as disjoint.
_DIR_AND_GLOB_SURFACE = [
    '- Adds `test/plan-marshall/plan-orchestrator/`',
    '- Adds `marketplace/bundles/plan-marshall/skills/plan-orchestrator/**`',
]


def _surfaces(plan_context) -> Any:
    """Run the verb against the fixture epic.

    Returns ``Any`` rather than ``dict``: the subject is reached through
    ``load_script_module``, so every handler is untyped at check time and a
    narrower annotation would be a claim mypy cannot substantiate.
    """
    return cmd_corpus_surfaces(_SURFACES_ARGS)


def _row_for(result: Any, spec_name: str) -> Any:
    """The single ``specs[]`` row for one spec, asserting it is single."""
    match = [row for row in result['specs'] if row['spec'] == spec_name]
    assert len(match) == 1, f'{spec_name} contributed {len(match)} rows, expected exactly 1'
    return match[0]


class TestCorpusSurfacesResolvesTheShapesTheOldReaderCouldNot:
    def test_a_directory_and_a_recursive_glob_resolve_to_entries(self, plan_context):
        # The defect, pinned at the verb: the pre-change reader required a ``/``
        # AND a trailing ``.ext``, so BOTH of these resolved to nothing and the
        # spec contributed no comparable path at all.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=list(_DIR_AND_GLOB_SURFACE))

        row = _row_for(_surfaces(plan_context), 'PLAN-01-alpha.md')

        assert row['derivation_status'] == SURFACE_DECLARATIVE
        assert row['claimed_count'] == len(_DIR_AND_GLOB_SURFACE), (
            f'{len(_DIR_AND_GLOB_SURFACE)} entries declared, {row["claimed_count"]} resolved'
        )
        assert row['admits_disjointness_check'] is True

    def test_the_resolved_entries_carry_their_kinds(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=list(_DIR_AND_GLOB_SURFACE))

        result = _surfaces(plan_context)

        kinds = {entry['kind'] for entry in result['claimed']}
        assert kinds == {'directory', 'recursive_glob'}, (
            f'expected both entry shapes to be classified, got {sorted(kinds)}'
        )


class TestCorpusSurfacesThirdState:
    """An unresolvable declaration is its own state, and it never reads as disjoint."""

    def test_a_spec_with_no_surface_section_is_absent_not_an_empty_surface(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec_without_surface_section(plan_context, 'PLAN-01-alpha.md')

        row = _row_for(_surfaces(plan_context), 'PLAN-01-alpha.md')

        assert row['derivation_status'] == SURFACE_ABSENT
        assert row['admits_disjointness_check'] is False
        assert row['claimed_count'] == 0

    def test_a_present_but_unresolvable_surface_is_prose_not_absent(self, plan_context):
        # The matched partner of the case above. Both resolve to zero paths, and
        # collapsing them is the defect: only ONE of them is a spec that failed
        # to declare a surface at all.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=list(_DEFAULT_SURFACE))

        row = _row_for(_surfaces(plan_context), 'PLAN-01-alpha.md')

        assert row['derivation_status'] == SURFACE_PROSE
        assert row['admits_disjointness_check'] is False
        assert row['claimed_count'] == 0

    def test_a_declarative_surface_is_the_only_state_that_admits(self, plan_context):
        # Positive control for the two negatives above: without it, a verb that
        # returned False for EVERY spec would pass both of them.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec_without_surface_section(plan_context, 'PLAN-02-beta.md')

        result = _surfaces(plan_context)

        admitting = {r['spec'] for r in result['specs'] if r['admits_disjointness_check']}
        assert admitting == {'PLAN-01-alpha.md'}
        assert result['admitting_count'] == 1
        assert result['indeterminate_count'] == 1

    def test_every_non_declarative_state_is_in_the_indeterminate_set(self):
        """The admission rule is derived from the vocabulary, not hand-listed.

        A state added to :data:`SURFACE_STATES` later is indeterminate unless it
        is explicitly ``declarative``, so a new class cannot default into
        admitting the gate by being forgotten here.
        """
        assert SURFACE_INDETERMINATE_STATES == frozenset(SURFACE_STATES) - {SURFACE_DECLARATIVE}
        assert SURFACE_DECLARATIVE not in SURFACE_INDETERMINATE_STATES
        for state in (SURFACE_DERIVED, SURFACE_PROSE, SURFACE_ABSENT, SURFACE_UNREADABLE):
            assert state in SURFACE_INDETERMINATE_STATES


class TestCorpusSurfacesPublishesItsPopulation:
    def test_the_class_tally_spans_the_whole_vocabulary_including_zeroes(self, plan_context):
        # Only two of the five classes are populated by this fixture, so the
        # other three are the ones that must still appear — as stated zeros.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=list(_DEFAULT_SURFACE))

        result = _surfaces(plan_context)

        tallied = [row['derivation_status'] for row in result['class_tally']]
        assert tallied == list(SURFACE_STATES), (
            'the tally must span the WHOLE vocabulary in its declared order, so a '
            'class no spec is in publishes a stated zero instead of vanishing'
        )
        counts = {row['derivation_status']: row['count'] for row in result['class_tally']}
        assert counts[SURFACE_DECLARATIVE] == 1
        assert counts[SURFACE_PROSE] == 1
        assert counts[SURFACE_DERIVED] == 0
        assert counts[SURFACE_ABSENT] == 0
        assert counts[SURFACE_UNREADABLE] == 0

    def test_the_tally_reconciles_with_the_population_it_was_computed_over(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec_without_surface_section(plan_context, 'PLAN-02-beta.md')

        result = _surfaces(plan_context)

        assert result['specs_total'] == 2, 'the corpus did not materialize'
        assert sum(row['count'] for row in result['class_tally']) == result['specs_total']
        assert len(result['specs']) == result['specs_scanned'] == result['specs_total']
        assert result['admitting_count'] + result['indeterminate_count'] == result['specs_total']

    def test_the_payload_names_its_governing_authority(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = _surfaces(plan_context)

        assert 'ADR-019' in result['governing_authority']
        assert 'indeterminate' in result['governing_authority']


class TestCrossCheckPublishesTheComparedPopulation:
    """``file_overlap_match_count: 0`` must state WHICH zero it is."""

    def test_an_indeterminate_spec_is_counted_apart_from_a_compared_one(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec_without_surface_section(plan_context, 'PLAN-02-beta.md')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['specs_scanned'] == 2
        assert result['specs_comparable'] == 1
        assert result['specs_indeterminate'] == 1
        assert result['compared_path_count'] == 1

    def test_a_zero_overlap_rides_with_the_population_that_produced_it(self, plan_context):
        # The whole point: a corpus whose every spec is unresolvable reports NO
        # overlap — and the counts beside it say that nothing was comparable,
        # rather than leaving the zero to read as a checked negative.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec_without_surface_section(plan_context, 'PLAN-01-alpha.md')
        _write_spec_without_surface_section(plan_context, 'PLAN-02-beta.md')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_match_count'] == 0
        assert result['specs_comparable'] == 0, (
            'a zero overlap over a zero comparable population is an UNCHECKED negative, and the payload has to say so'
        )
        assert result['specs_indeterminate'] == 2
        assert result['compared_path_count'] == 0
        # Both specs sit on staged rows, so the scan counts them as
        # indeterminate candidates while the gate leaves both out by reason.
        assert _candidate_tally(result)[(CANDIDATE_KIND_CORPUS_SPEC, CANDIDATE_INDETERMINATE)] == 2
        assert _excluded_for(result, CANDIDATE_KIND_CORPUS_SPEC) == {
            **_NO_EXCLUSION,
            GATE_EXCLUDED_ROW_NOT_IN_FLIGHT: 2,
        }
        assert result['gate_candidates_indeterminate'] == 0

    def test_a_real_overlap_still_reports_with_a_non_empty_compared_population(self, plan_context):
        # Matched positive control: the counts above must not be green merely
        # because nothing ever collides.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['file_overlap_match_count'] == 1
        assert result['specs_comparable'] == 1
        assert result['compared_path_count'] == 1

    def test_a_DERIVED_spec_that_also_resolves_paths_is_not_comparable(self, plan_context):
        # The state where comparability-by-non-empty-paths and the published
        # ``admits_disjointness_check`` predicate disagreed. ``classify_spec``
        # assigns DERIVED on the token alone, BEFORE it considers resolved
        # entries, so a spec can be derived AND resolve a real path — and only
        # this shape separates the two rules. A spec that resolves nothing is
        # excluded by either of them, so it cannot witness the difference.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            surface_lines=[
                '- DERIVED from the plans this one supersedes.',
                *_surface(SHARED_PATH),
            ],
        )
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)
        surfaces_row = _row_for(_surfaces(plan_context), 'PLAN-01-alpha.md')

        assert surfaces_row['derivation_status'] == SURFACE_DERIVED
        assert surfaces_row['claimed_count'] == 1, (
            'the fixture is only load-bearing if the derived spec DOES resolve a path'
        )
        assert surfaces_row['admits_disjointness_check'] is False
        assert result['specs_comparable'] == 0, (
            'a spec corpus surfaces reports as not admitting the check must not be counted '
            'comparable by cross-check: one spec, two verbs, one answer'
        )
        assert result['compared_path_count'] == 0
        assert result['file_overlap_match_count'] == 0, (
            'the record contract states an indeterminate spec contributes NO rows to the '
            'overlap matcher; a shared path must not produce one here'
        )
        assert result['specs_indeterminate'] == 1

    def test_the_surface_state_tally_spans_the_whole_vocabulary(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        tallied = [row['derivation_status'] for row in result['spec_surface_states']]
        assert tallied == list(SURFACE_STATES)
        assert sum(row['count'] for row in result['spec_surface_states']) == result['specs_total']
        assert result['spec_surfaces'] == [{'spec': 'PLAN-01-alpha.md', 'derivation_status': SURFACE_DECLARATIVE}]

    def test_the_tally_invariant_holds_when_a_SIBLING_epic_has_an_unreadable_spec(self, plan_context):
        # The population the test above cannot reach. Its fixture registers no
        # sibling epic, so the shared ``unreadable`` list holds only OWN entries
        # there and the sum-equals-total invariant passes whether the own tally is
        # derived from the own population or from that shared list. The two
        # derivations only disagree once a sibling contributes to the list — which
        # is exactly the state this fixture creates and that one cannot.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        broken = _epic_dir(plan_context, SIBLING_SLUG) / 'plans' / 'PLAN-77-broken.md'
        broken.parent.mkdir(parents=True, exist_ok=True)
        broken.write_bytes(b'\xff\xfe \xff')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['unreadable_count'] == 1, 'the sibling breakage must reach the shared list'
        assert result['specs_total'] == 1, "the sibling's spec is not one of OUR specs"
        assert sum(row['count'] for row in result['spec_surface_states']) == result['specs_total'], (
            'the own-corpus tally must be derived from the own population: reading the SHARED '
            'unreadable list here adds the sibling and breaks sum == specs_total'
        )
        unreadable_row = next(
            row for row in result['spec_surface_states'] if row['derivation_status'] == SURFACE_UNREADABLE
        )
        assert unreadable_row['count'] == 0, (
            'no OWN spec was unreadable, so the own unreadable tally is zero even though the shared list is not empty'
        )
        assert result['specs_indeterminate'] == 0, (
            'specs_indeterminate is an own-corpus figure and must not absorb the sibling either'
        )


# =============================================================================
# corpus cross-check — the CANDIDATE side of the same disclosure
# =============================================================================
#
# ``spec_surface_states`` measures this epic's own specs over the whole
# derivation vocabulary, so the SPEC side of the comparison is fully published.
# The candidate side had no counterpart at all, which left
# ``file_overlap_match_count: 0`` unable to distinguish *every candidate was
# compared and none overlapped* from *no candidate surface was derivable and
# nothing was compared* — the precise failure ADR-019 names, on the half of the
# comparison the spec-side tally cannot see.
#
# Each control below carries its matched partner, because the two readings
# produce the SAME zero overlap count and are separable only by the published
# candidate population: the unchecked negative (a non-zero indeterminate tally
# beside an empty match list) is pinned against the checked one (a comparable
# candidate that simply did not intersect).


def _candidate_tally(result: Any) -> dict:
    """The per-(kind, state) candidate tally, keyed for direct lookup."""
    return {
        (row['candidate_kind'], row['derivation_status']): row['count'] for row in result['candidate_derivation_states']
    }


def _candidate_population(result: Any) -> dict:
    """The per-kind candidate population the tally above was computed over."""
    return {row['candidate_kind']: row['population'] for row in result['candidate_population']}


class TestCrossCheckPublishesTheCandidatePopulation:
    """The candidate side spans its whole vocabulary, per ``candidate_kind``."""

    def test_the_tally_spans_the_whole_kind_and_state_cross_product(self, plan_context):
        # Only two of the three kinds are populated by this fixture, so the third
        # is the one that must still appear — as stated zeros across every state.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['candidate_kinds'] == list(CANDIDATE_KINDS)
        # The expected row count is DERIVED from the two declaring tuples, never
        # written as their product: a hardcoded number turns a valid vocabulary
        # extension red while production emits exactly the right rows. Guarded
        # non-empty, because a product with an empty factor is zero and would
        # make the equality below range over nothing.
        expected_rows = len(CANDIDATE_KINDS) * len(CANDIDATE_DERIVATION_STATES)
        assert expected_rows, (
            f'{len(CANDIDATE_KINDS)} kind(s) x {len(CANDIDATE_DERIVATION_STATES)} state(s) is an empty '
            'cross-product — the comparison below would check nothing'
        )
        assert len(result['candidate_derivation_states']) == expected_rows, (
            f'{len(result["candidate_derivation_states"])} row(s) emitted against the {expected_rows} the '
            'declared vocabularies span'
        )
        assert [(row['candidate_kind'], row['derivation_status']) for row in result['candidate_derivation_states']] == [
            (kind, state) for kind in CANDIDATE_KINDS for state in CANDIDATE_DERIVATION_STATES
        ], (
            'the tally must span the WHOLE cross-product in declared order, so a kind with no '
            'candidate and a state no candidate is in publish stated zeros instead of vanishing'
        )
        tally = _candidate_tally(result)
        assert tally[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_COMPARABLE)] == 1
        assert tally[(CANDIDATE_KIND_CORPUS_SPEC, CANDIDATE_COMPARABLE)] == 1
        assert all(tally[(CANDIDATE_KIND_SIBLING_EPIC_SPEC, state)] == 0 for state in CANDIDATE_DERIVATION_STATES), (
            'the unpopulated kind must still report a row per state'
        )

    def test_every_kind_tally_reconciles_with_its_own_population(self, plan_context):
        # A corpus carrying all three kinds at once, so the identity is asserted
        # over a population where each kind is non-empty rather than only one.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_surface(OTHER_PATH))
        _write_spec(
            plan_context,
            'PLAN-77-sibling.md',
            epic_dir=_epic_dir(plan_context, SIBLING_SLUG),
            surface_lines=_surface(SHARED_PATH),
        )
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        tally = _candidate_tally(result)
        population = _candidate_population(result)
        # The KEY SET is derived from the declared vocabulary and only the
        # fixture's own counts are overridden onto it, so a kind added to
        # ``CANDIDATE_KINDS`` arrives here as the stated zero a kind with no
        # candidate legitimately reports. Hand-listing the keys instead made a
        # VALID vocabulary extension turn this red while production emitted
        # exactly the right rows — the test pinning the vocabulary rather than
        # the behaviour.
        assert CANDIDATE_KINDS, 'the declared kind vocabulary is empty — the derived expectation checks nothing'
        expected_population = dict.fromkeys(CANDIDATE_KINDS, 0) | {
            CANDIDATE_KIND_SIBLING_EPIC_SPEC: 1,
            CANDIDATE_KIND_LIVE_PLAN: 1,
            CANDIDATE_KIND_CORPUS_SPEC: 2,
        }
        assert population == expected_population, 'the candidate populations did not materialize'
        for kind in CANDIDATE_KINDS:
            assert sum(tally[(kind, state)] for state in CANDIDATE_DERIVATION_STATES) == population[kind], (
                f'{kind} tally does not reconcile with the population it was computed over'
            )
        assert result['candidates_total'] == sum(population.values())
        assert result['candidates_comparable'] + result['candidates_indeterminate'] == result['candidates_total']

    def test_the_corpus_spec_population_counts_every_own_spec(self, plan_context):
        # The own corpus is a candidate population too, and it is counted over
        # ``specs_total`` — the unreadable own spec included, since it is a
        # candidate that could not be read rather than one that is absent.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        broken = _epic_dir(plan_context) / 'plans' / 'PLAN-02-broken.md'
        broken.write_bytes(b'\xff\xfe \xff')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        tally = _candidate_tally(result)
        assert _candidate_population(result)[CANDIDATE_KIND_CORPUS_SPEC] == result['specs_total'] == 2
        assert tally[(CANDIDATE_KIND_CORPUS_SPEC, CANDIDATE_COMPARABLE)] == 1
        assert tally[(CANDIDATE_KIND_CORPUS_SPEC, CANDIDATE_UNREADABLE)] == 1

    def test_an_indeterminate_candidate_refuses_the_determinacy_verdict(self, plan_context):
        """The ENFORCEMENT half: publishing the count never blocked anything.

        The ``next`` admission rule reads the candidate's own comparison row, so
        an indeterminate GATE candidate has to make that row false — otherwise a
        declarative spec with no overlap row is admitted while part of the
        comparison never happened. The epic-wide roll-up follows the rows.
        """
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['gate_candidates_indeterminate'] == 1, 'the indeterminate gate candidate did not materialize'
        assert result['file_overlap_match_count'] == 0, (
            'the arm is only load-bearing where the overlap list is empty — that is the state a '
            'two-conjunct rule read as clean'
        )
        assert [row['comparison_determinate'] for row in result['spec_comparisons']] == [False]
        assert result['candidate_comparison_determinate'] is False

    def test_the_refused_verdict_names_the_kind_and_state_behind_it(self, plan_context):
        """A refusal that says WHY, derived from the tally rather than composed.

        Asserted against the GATE tally in the same payload, so the reason is
        checked against the rows it claims to summarise instead of against a
        literal. A third candidate — a readable, non-comparable sibling spec on
        a shipped row — is in the scan tally and left out of the gate, so a
        reason still derived from the scan tally would name a cell this one
        must not.
        """
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        broken = _epic_dir(plan_context, SIBLING_SLUG) / 'plans' / 'PLAN-78-broken.md'
        _seed_gate_sibling(plan_context, 'shipped')
        broken.write_bytes(b'\xff\xfe \xff')
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)
        reason = result['candidate_indeterminate_reason']

        assert result['candidate_comparison_determinate'] is False
        scan_tally = _candidate_tally(result)
        tally = _gate_tally(result)
        excluded_cell = (CANDIDATE_KIND_SIBLING_EPIC_SPEC, CANDIDATE_INDETERMINATE)
        assert scan_tally[excluded_cell] == 1, 'the excluded sibling did not reach the scan tally'
        assert tally[excluded_cell] == 0, 'the excluded sibling is still in the gate tally'
        assert f'{excluded_cell[0]} {excluded_cell[1]}' not in reason, (
            f'the reason {reason!r} names a candidate the gate left out'
        )
        non_contributing = [
            (kind, state)
            for kind in CANDIDATE_KINDS
            for state in CANDIDATE_DERIVATION_STATES
            if state in CANDIDATE_NON_CONTRIBUTING_STATES and tally[(kind, state)]
        ]
        assert non_contributing, 'the fixture produced no non-contributing candidate — the reason has nothing to name'
        for kind, state in non_contributing:
            assert f'{kind} {state}: {tally[(kind, state)]}' in reason, (
                f'the reason {reason!r} does not name the {kind}/{state} cell it was derived from'
            )

    def test_a_fully_comparable_corpus_admits_and_names_nothing(self, plan_context):
        """The matched control: the verdict is a MEASUREMENT, not a constant.

        Without this arm a verdict hardwired to ``False`` — and a reason that
        always said something — would satisfy both arms above.
        """
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['candidates_comparable'] >= 2, 'the comparable population did not materialize'
        assert _gate_population(result)[CANDIDATE_KIND_LIVE_PLAN] == 1, 'the gate population did not materialize'
        assert result['gate_candidates_indeterminate'] == 0
        assert [row['comparison_determinate'] for row in result['spec_comparisons']] == [True]
        assert result['candidate_comparison_determinate'] is True
        assert result['candidate_indeterminate_reason'] == '', (
            'a determinate comparison must name no shortfall — a non-empty reason beside a true '
            'verdict would give the admission site two answers'
        )

    def test_the_verdict_and_the_roll_up_can_never_disagree(self, plan_context):
        """The gate count and the roll-up are one fact — pinned across both arms.

        The rows agree with them on this fixture only. A readable,
        non-comparable sibling spec on a shipped row rides in both arms: it
        keeps the SCAN count non-zero throughout, so an identity still written
        against that count would fail the determinate arm.
        """
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _seed_gate_sibling(plan_context, 'shipped')
        _write_live_plan(plan_context, 'fixture-live-comparable', affected_files=[OTHER_PATH])
        determinate = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        _write_live_plan(plan_context, 'fixture-live-unmeasured', affected_files=[])
        indeterminate = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        for payload in (determinate, indeterminate):
            assert payload['candidates_indeterminate'] >= 1, 'the excluded sibling did not reach the scan count'
            assert payload['spec_comparisons'], 'the roll-up must be checked against a non-empty row set'
            assert payload['candidate_comparison_determinate'] == (payload['gate_candidates_indeterminate'] == 0)
            assert payload['candidate_comparison_determinate'] == all(
                row['comparison_determinate'] for row in payload['spec_comparisons']
            )
            assert bool(payload['candidate_indeterminate_reason']) is not payload['candidate_comparison_determinate']
        assert determinate['candidate_comparison_determinate'] is True
        assert indeterminate['candidate_comparison_determinate'] is False

    def test_the_payload_names_its_candidate_governing_authority(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert 'ADR-019' in result['candidate_governing_authority']
        assert 'unchecked negative' in result['candidate_governing_authority']


class TestCrossCheckCandidateZeroStatesWhichZeroItIs:
    """The matched pair: an UNCHECKED zero overlap against a CHECKED one."""

    def test_an_indeterminate_candidate_leaves_a_zero_overlap_unchecked(self, plan_context):
        # Positive control. The live candidate has no captured footprint, so it
        # contributes no row to the matcher at all — the overlap count is zero
        # because nothing was compared, and the candidate tally has to say so.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        tally = _candidate_tally(result)
        assert result['file_overlap_match_count'] == 0
        assert tally[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_INDETERMINATE)] == 1
        assert tally[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_COMPARABLE)] == 0
        assert result['candidates_indeterminate'] >= 1, (
            'a zero overlap beside a non-zero candidate-indeterminate count is an UNCHECKED '
            'negative, and the payload has to say so'
        )

    def test_a_comparable_candidate_that_does_not_intersect_leaves_it_checked(self, plan_context):
        # Matched negative control: the SAME zero overlap count, reached the other
        # way. Without this pair the assertion above is equally consistent with a
        # tally that reported every candidate indeterminate.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        tally = _candidate_tally(result)
        assert result['file_overlap_match_count'] == 0
        assert tally[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_COMPARABLE)] == 1
        assert tally[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_INDETERMINATE)] == 0
        assert result['candidates_indeterminate'] == 0, (
            'every candidate declared a comparable surface, so this zero overlap IS a checked negative'
        )

    def test_an_unreadable_candidate_is_held_apart_from_an_indeterminate_one(self, plan_context):
        # The two different zeros, in ONE payload: a sibling spec nothing could
        # read, and a live plan that was read and declared nothing comparable.
        # Collapsing them would report an unread candidate as a read-and-empty one.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        broken = _epic_dir(plan_context, SIBLING_SLUG) / 'plans' / 'PLAN-77-broken.md'
        broken.parent.mkdir(parents=True, exist_ok=True)
        broken.write_bytes(b'\xff\xfe \xff')
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        tally = _candidate_tally(result)
        assert tally[(CANDIDATE_KIND_SIBLING_EPIC_SPEC, CANDIDATE_UNREADABLE)] == 1
        assert tally[(CANDIDATE_KIND_SIBLING_EPIC_SPEC, CANDIDATE_INDETERMINATE)] == 0
        assert tally[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_INDETERMINATE)] == 1
        assert tally[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_UNREADABLE)] == 0
        assert result['candidates_indeterminate'] == 2, (
            'both non-contributing states roll up into the indeterminate total, which is what '
            'makes the empty match list readable as unchecked'
        )

    def test_an_indeterminate_spec_candidate_is_counted_apart_from_a_comparable_one(self, plan_context):
        # The corpus_spec kind's own pair: one own spec declaring a resolvable
        # surface, one declaring none at all.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec_without_surface_section(plan_context, 'PLAN-02-beta.md')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        tally = _candidate_tally(result)
        assert tally[(CANDIDATE_KIND_CORPUS_SPEC, CANDIDATE_COMPARABLE)] == 1
        assert tally[(CANDIDATE_KIND_CORPUS_SPEC, CANDIDATE_INDETERMINATE)] == 1
        assert tally[(CANDIDATE_KIND_CORPUS_SPEC, CANDIDATE_UNREADABLE)] == 0
        # Both rows are staged: the scan tally above is unchanged by the gate,
        # which leaves both specs out under ``row_not_in_flight``.
        assert _excluded_for(result, CANDIDATE_KIND_CORPUS_SPEC) == {
            **_NO_EXCLUSION,
            GATE_EXCLUDED_ROW_NOT_IN_FLIGHT: 2,
        }
        assert _gate_population(result)[CANDIDATE_KIND_CORPUS_SPEC] == 0


class TestCandidateTallyReportsUnobservedStatesAndStandsAlone:
    """An unobserved state still reports a row, and the payload needs no sibling read."""

    def test_a_state_the_producer_can_never_reach_still_reports_a_row(self, plan_context):
        # The sharpest unobserved-state case in the whole tally. A live plan is
        # built from a directory walk that degrades an unreadable plan to an EMPTY
        # surface rather than to no record, so the ``live_plan``/``unreadable``
        # cell is structurally unreachable — and it is exactly the cell a tally
        # derived from the states actually OBSERVED would silently omit. Deriving
        # from the declared vocabulary is what turns it into a stated zero, which
        # a reader can tell apart from a missing row.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        unreachable = [
            row
            for row in result['candidate_derivation_states']
            if row['candidate_kind'] == CANDIDATE_KIND_LIVE_PLAN and row['derivation_status'] == CANDIDATE_UNREADABLE
        ]
        assert len(unreachable) == 1, (
            'the structurally unreachable cell must still be present as one row — its absence '
            'and a measured zero are the two readings this tally exists to separate'
        )
        assert unreachable[0]['count'] == 0
        assert _candidate_population(result)[CANDIDATE_KIND_LIVE_PLAN] == 1, (
            'the stated zero is only meaningful beside a non-empty population for that kind'
        )

    def test_a_kind_with_no_candidate_at_all_still_reports_every_state(self, plan_context):
        # The same property one level up: this fixture registers no sibling epic,
        # so the whole ``sibling_epic_spec`` kind is unobserved. Its rows must
        # still be there, and its population must read as the measured zero it is.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        sibling_rows = [
            row
            for row in result['candidate_derivation_states']
            if row['candidate_kind'] == CANDIDATE_KIND_SIBLING_EPIC_SPEC
        ]
        assert [row['derivation_status'] for row in sibling_rows] == list(CANDIDATE_DERIVATION_STATES)
        assert all(row['count'] == 0 for row in sibling_rows)
        assert _candidate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 0

    def test_the_two_zeros_are_separable_from_this_payload_alone(self, plan_context):
        # The self-sufficiency requirement, asserted as such: both readings are
        # produced from the SAME verb in one test, and the discriminating fields
        # are read off ``cmd_corpus_cross_check``'s own payload — no ``corpus
        # surfaces`` row, no ``corpus verdicts`` row, no second call. A reader
        # holding only this payload can tell them apart.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, 'fixture-live-unmeasured', affected_files=[])
        unchecked = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        _write_live_plan(plan_context, 'fixture-live-disjoint', affected_files=[OTHER_PATH])
        both = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert unchecked['file_overlap_match_count'] == both['file_overlap_match_count'] == 0, (
            'the two readings must share the overlap count, or the discrimination is trivial'
        )
        assert unchecked['candidates_indeterminate'] == 1
        assert unchecked['candidates_comparable'] == 1, 'the own spec is the comparable candidate here'
        assert both['candidates_indeterminate'] == 1
        assert both['candidates_comparable'] == 2, (
            'adding a comparable live plan must move the comparable roll-up, so the two counts '
            'together — and not the overlap count — are what separate an unchecked negative '
            'from a checked one'
        )

    def test_the_candidate_total_is_not_the_scanned_count(self, plan_context):
        # The two near-synonyms, pinned apart on a population where they differ.
        # ``candidates_scanned`` counts the sibling and live candidates that were
        # READ into the matcher's pair list; ``candidates_total`` is the whole
        # candidate population the tally was computed over — own specs included,
        # and an unreadable candidate counted rather than dropped.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        broken = _epic_dir(plan_context, SIBLING_SLUG) / 'plans' / 'PLAN-77-broken.md'
        broken.parent.mkdir(parents=True, exist_ok=True)
        broken.write_bytes(b'\xff\xfe \xff')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['candidates_scanned'] == 0, 'an unreadable candidate never enters the pair list'
        assert result['candidates_total'] == 2, (
            'the unreadable sibling and this epic own spec are both in the candidate population'
        )


class TestCandidateVocabularyIsDerivedNotHandListed:
    """The candidate vocabulary owns its own bindings and derives its subsets."""

    def test_every_non_comparable_state_is_non_contributing(self):
        # Derived by subtraction, so a state added later is non-contributing
        # unless it is explicitly ``comparable`` — a new class cannot default
        # into counting as checked by being forgotten.
        assert CANDIDATE_NON_CONTRIBUTING_STATES == frozenset(CANDIDATE_DERIVATION_STATES) - {CANDIDATE_COMPARABLE}
        assert CANDIDATE_COMPARABLE not in CANDIDATE_NON_CONTRIBUTING_STATES
        for state in (CANDIDATE_INDETERMINATE, CANDIDATE_UNREADABLE):
            assert state in CANDIDATE_NON_CONTRIBUTING_STATES

    def test_the_candidate_vocabulary_has_its_own_binding(self):
        # It coincides in spelling with the verdict and readiness vocabularies,
        # so a single shared name would let a change to any one silently move the
        # others. The value equality is asserted alongside the separation so this
        # reads as "three names, same spelling" rather than as a divergence.
        assert CANDIDATE_INDETERMINATE == _orch.VERDICT_INDETERMINATE == _orch.READINESS_INDETERMINATE
        assert {'CANDIDATE_INDETERMINATE', 'VERDICT_INDETERMINATE', 'READINESS_INDETERMINATE'} <= set(dir(_orch)), (
            'each vocabulary owns its own name — a missing one means two of them were merged'
        )
        assert not hasattr(_orch, 'INDETERMINATE'), (
            'a shared binding is back — a change to any one vocabulary would silently move the others'
        )

    def test_the_kind_vocabulary_matches_the_kinds_the_matcher_emits(self, plan_context):
        # Population-derived rather than asserted: the kinds the collision rows
        # actually carry must be members of the declared tuple, so a fourth kind
        # added at a call site without a tuple entry cannot slip past the tally.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(
            plan_context,
            'PLAN-77-sibling.md',
            epic_dir=_epic_dir(plan_context, SIBLING_SLUG),
            surface_lines=_surface(SHARED_PATH),
        )
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        emitted_kinds = {row['candidate_kind'] for row in result['file_overlap_matches']}
        assert emitted_kinds == set(CANDIDATE_KINDS), (
            f'the fixture must exercise every declared kind, got {sorted(emitted_kinds)}'
        )


# =============================================================================
# corpus cross-check — the two entries that are never candidates
# =============================================================================
#
# Two entries the store walks reach are not candidates for duplicate work, and
# both are left out of the comparison BEFORE anything is counted:
#
# - the queried epic's own DATED ARCHIVE SNAPSHOT — an entry of the archived
#   root named ``{slug}-YY-MM-DD`` or ``{slug}-YY-MM-DD-NN`` while the slug has a
#   live tree. It is the same epic under another name, so comparing against it
#   scores the corpus against a stale copy of itself;
# - the plan-less sentinel's directory in the plan store. It carries a
#   ``status.json`` and is not a plan: it never declares a footprint, so as a
#   live candidate it holds the comparison indeterminate on its own.
#
# Neither exclusion is silent — the payload names each with a stated count — and
# each is deliberately NARROW. Every positive control therefore rides with the
# near-misses that must still be enumerated and compared: on the snapshot side a
# genuinely distinct archived epic, a dated snapshot of a DIFFERENT slug, names
# that only resemble the suffix grammar, the dated name in the ACTIVE root, and
# an archived-only queried slug; on the sentinel side a REAL plan that has no
# captured footprint. Without them, an exclusion that also swallowed real
# siblings or real pre-footprint plans would satisfy every positive assertion.

#: The two suffix forms a dated archive snapshot appends to the epic's slug: the
#: date alone, and the date followed by a two-digit ordinal.
_DATED_SNAPSHOT_SUFFIXES = ('-26-09-21', '-26-09-21-01')
_DATED_SNAPSHOT_SUFFIX_IDS = ('date', 'date-and-ordinal')
# Non-vacuity guard for the parametrizations below — an empty tuple would drop
# every snapshot control to zero cases instead of failing loudly.
assert _DATED_SNAPSHOT_SUFFIXES, '_DATED_SNAPSHOT_SUFFIXES must not be empty'
assert len(_DATED_SNAPSHOT_SUFFIX_IDS) == len(_DATED_SNAPSHOT_SUFFIXES)

#: Archived directory names that BEGIN with the fixture slug and END in date-like
#: digits, yet sit outside the snapshot grammar: something between the slug and
#: the date, a four-digit year, and a truncated date.
_DATED_SNAPSHOT_NEAR_MISSES = (
    f'{SLUG}-extra-26-09-21',
    f'{SLUG}-2026-09-21',
    f'{SLUG}-26-09',
)
_DATED_SNAPSHOT_NEAR_MISS_IDS = ('infix-before-date', 'four-digit-year', 'truncated-date')
assert _DATED_SNAPSHOT_NEAR_MISSES, '_DATED_SNAPSHOT_NEAR_MISSES must not be empty'
assert len(_DATED_SNAPSHOT_NEAR_MISS_IDS) == len(_DATED_SNAPSHOT_NEAR_MISSES)

#: The one spec every snapshot NEGATIVE control plants in its candidate tree. It
#: declares the surface the queried epic's own spec declares, so "still compared"
#: is observable as an overlap row naming the candidate — a population count
#: alone would also be satisfied by a tree that was counted and never scored.
_PLANTED_SPEC = 'PLAN-77-sibling.md'


def _seed_queried_epic(plan_context, *, archived_only: bool = False) -> None:
    """Seed the queried epic's own corpus: one spec declaring ``SHARED_PATH``.

    The default seeds the LIVE tree, ledger included. ``archived_only`` writes
    the same spec under the ARCHIVED root and seeds nothing in the active one —
    the shape of an archived epic queried directly, where the queried slug has
    no live tree at all.
    """
    if archived_only:
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            epic_dir=_archived_epic_dir(plan_context, SLUG),
            surface_lines=_surface(SHARED_PATH),
        )
        return
    _write_status(plan_context, [_row('PLAN-01')])
    _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))


def _plant_overlapping_spec(plan_context, epic_dir: Path) -> None:
    """Plant :data:`_PLANTED_SPEC` in ``epic_dir``, declaring the own spec's surface."""
    _write_spec(plan_context, _PLANTED_SPEC, epic_dir=epic_dir, surface_lines=_surface(SHARED_PATH))


def _assert_still_enumerated_and_compared(result: Any, candidate_root: str) -> None:
    """Assert ONE sibling tree was walked, counted and scored, and nothing excluded.

    The shared body of every snapshot negative control. The three readings are
    separate facts and each is asserted: the tree counts as a scanned epic, its
    spec is in the sibling population as a comparable candidate, and the matcher
    produced the overlap row that names it.
    """
    assert result['status'] == 'success'
    assert result['excluded_self_snapshot_count'] == 0, f'{candidate_root} was excluded as a self-snapshot'
    assert result['excluded_self_snapshots'] == []
    assert result['epics_scanned'] == 1, f'{candidate_root} was not enumerated as a sibling epic'
    assert _candidate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 1
    assert _candidate_tally(result)[(CANDIDATE_KIND_SIBLING_EPIC_SPEC, CANDIDATE_COMPARABLE)] == 1
    sibling_overlap_candidates = [
        row['candidate']
        for row in result['file_overlap_matches']
        if row['candidate_kind'] == CANDIDATE_KIND_SIBLING_EPIC_SPEC
    ]
    assert sibling_overlap_candidates == [f'{candidate_root}/{_PLANTED_SPEC}'], (
        f'{candidate_root} was counted but never compared — its declared surface is the own '
        "spec's, so a scored candidate must produce exactly one overlap row"
    )


class TestCrossCheckExcludesOwnDatedSnapshot:
    """Positive control: the queried epic's own dated archive snapshot is no sibling."""

    @pytest.mark.parametrize('suffix', _DATED_SNAPSHOT_SUFFIXES, ids=_DATED_SNAPSHOT_SUFFIX_IDS)
    def test_should_exclude_the_snapshot_and_name_the_exclusion(self, plan_context, suffix):
        # The snapshot holds a copy of the live spec (the SAME declared surface —
        # an overlap row if it were scored) and a second spec that both cites the
        # live spec's pointer (an origin row if it were scored) and declares no
        # resolvable surface (a sibling ``indeterminate`` if it were tallied). So
        # every assertion below has something to fail on.
        snapshot_name = f'{SLUG}{suffix}'
        snapshot_dir = _archived_epic_dir(plan_context, snapshot_name)
        _seed_queried_epic(plan_context)
        _write_spec(plan_context, 'PLAN-01-alpha.md', epic_dir=snapshot_dir, surface_lines=_surface(SHARED_PATH))
        _write_spec(
            plan_context,
            'PLAN-02-beta.md',
            epic_dir=snapshot_dir,
            objective=f'Follows {_pointer("PLAN-01-alpha.md")}.',
        )

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['status'] == 'success'
        assert result['specs_total'] == 1, 'the live corpus did not materialize'
        assert len(list((snapshot_dir / 'plans').glob('PLAN-*.md'))) == 2, (
            'the archived snapshot corpus did not materialize'
        )
        assert result['excluded_self_snapshots'] == [snapshot_name]
        assert result['excluded_self_snapshot_count'] == 1
        assert result['epics_scanned'] == 0, 'the snapshot was still counted as a scanned sibling epic'
        assert _candidate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 0
        tally = _candidate_tally(result)
        assert CANDIDATE_DERIVATION_STATES, 'an empty state vocabulary would make the tally sweep below vacuous'
        assert {state: tally[(CANDIDATE_KIND_SIBLING_EPIC_SPEC, state)] for state in CANDIDATE_DERIVATION_STATES} == (
            dict.fromkeys(CANDIDATE_DERIVATION_STATES, 0)
        ), 'the snapshot corpus still contributes to the sibling tally'
        prefix = f'{snapshot_name}/'
        for field in ('file_overlap_matches', 'source_origin_matches'):
            from_snapshot = [row['candidate'] for row in result[field] if row['candidate'].startswith(prefix)]
            assert from_snapshot == [], f'{field} still carries rows scored against the snapshot'
        assert result['candidates_indeterminate'] == 0, "the snapshot's non-declarative spec was still scanned"
        assert _gate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 0
        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _NO_EXCLUSION, (
            'the snapshot is left out of the scan itself, so it is counted under no gate exclusion reason either'
        )
        assert result['gate_candidates_indeterminate'] == 0, (
            "the snapshot's non-declarative spec still holds the comparison indeterminate"
        )
        assert result['candidate_comparison_determinate'] is True


#: ``(name, queried slug, epic names in the stores, own?)``. Each contested name
#: rides beside the same name uncontested, in BOTH directions: the other claimant
#: is the longer owner (``alpha-12``) in one pair and the shorter (``alpha``) in
#: the other.
_OWN_SNAPSHOT_CASES = (
    ('alpha-26-09-21', 'alpha', {'alpha'}, True),
    ('alpha-26-09-21-01', 'alpha', {'alpha'}, True),
    ('alpha-12-26-09-21', 'alpha', {'alpha'}, True),
    ('alpha-12-26-09-21', 'alpha', {'alpha', 'alpha-12'}, False),
    ('alpha-26-09-11-01', 'alpha-26', {'alpha-26'}, True),
    ('alpha-26-09-11-01', 'alpha-26', {'alpha-26', 'alpha'}, False),
    ('beta-26-09-21', 'alpha', {'alpha', 'beta'}, False),
)
_OWN_SNAPSHOT_CASE_IDS = (
    'date',
    'date-and-ordinal',
    'four-groups-uncontested',
    'four-groups-claimed-by-longer-slug',
    'three-groups-uncontested',
    'three-groups-claimed-by-shorter-slug',
    'another-slug',
)
assert _OWN_SNAPSHOT_CASES, '_OWN_SNAPSHOT_CASES must not be empty'


class TestOwnDatedSnapshotPredicate:
    """A name is the queried epic's own snapshot only when no other epic can claim it."""

    @pytest.mark.parametrize(('name', 'slug', 'epic_names', 'own'), _OWN_SNAPSHOT_CASES, ids=_OWN_SNAPSHOT_CASE_IDS)
    def test_should_decide_ownership_against_the_store(self, name, slug, epic_names, own):
        assert _orch._is_own_dated_snapshot(name, slug, epic_names) is own


class TestCrossCheckDatedSnapshotNearMisses:
    """Negative controls: each near-miss is still enumerated, compared, and unexcluded."""

    def test_a_distinct_archived_epic_is_still_a_sibling(self, plan_context):
        _seed_queried_epic(plan_context)
        _plant_overlapping_spec(plan_context, _archived_epic_dir(plan_context, ARCHIVED_SLUG))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        _assert_still_enumerated_and_compared(result, ARCHIVED_SLUG)

    @pytest.mark.parametrize('suffix', _DATED_SNAPSHOT_SUFFIXES, ids=_DATED_SNAPSHOT_SUFFIX_IDS)
    def test_a_dated_snapshot_of_a_different_slug_is_still_a_sibling(self, plan_context, suffix):
        # Another epic's snapshot is real archived work this corpus can duplicate.
        other_snapshot = f'{SIBLING_SLUG}{suffix}'
        _seed_queried_epic(plan_context)
        _plant_overlapping_spec(plan_context, _archived_epic_dir(plan_context, other_snapshot))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        _assert_still_enumerated_and_compared(result, other_snapshot)

    def test_a_snapshot_of_an_existing_prefix_sharing_epic_is_still_a_sibling(self, plan_context):
        # ``{SLUG}-12-26-09-21`` reads two ways by name alone: the queried epic's
        # snapshot with ordinal 21, or the plain dated snapshot of the epic
        # ``{SLUG}-12``. That epic exists here, so the name is ITS snapshot.
        owner = f'{SLUG}-12'
        other_snapshot = f'{owner}-26-09-21'
        _seed_queried_epic(plan_context)
        _archived_epic_dir(plan_context, owner).mkdir(parents=True)
        _plant_overlapping_spec(plan_context, _archived_epic_dir(plan_context, other_snapshot))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['status'] == 'success'
        assert result['excluded_self_snapshots'] == [], f'{other_snapshot} was excluded as a self-snapshot'
        assert result['excluded_self_snapshot_count'] == 0
        assert _candidate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 1
        overlap_candidates = [
            row['candidate']
            for row in result['file_overlap_matches']
            if row['candidate_kind'] == CANDIDATE_KIND_SIBLING_EPIC_SPEC
        ]
        assert overlap_candidates == [f'{other_snapshot}/{_PLANTED_SPEC}']

    @pytest.mark.parametrize('name', _DATED_SNAPSHOT_NEAR_MISSES, ids=_DATED_SNAPSHOT_NEAR_MISS_IDS)
    def test_a_name_outside_the_suffix_grammar_is_still_a_sibling(self, plan_context, name):
        # Each name starts with the queried slug and ends in date-like digits, so
        # a match anchored on only ONE end of the name would exclude it.
        _seed_queried_epic(plan_context)
        _plant_overlapping_spec(plan_context, _archived_epic_dir(plan_context, name))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        _assert_still_enumerated_and_compared(result, name)

    @pytest.mark.parametrize('suffix', _DATED_SNAPSHOT_SUFFIXES, ids=_DATED_SNAPSHOT_SUFFIX_IDS)
    def test_the_dated_name_in_the_active_root_is_still_a_sibling(self, plan_context, suffix):
        # The same name the positive control excludes, in the OTHER store root:
        # an active epic is a live epic in its own right, whatever it is called.
        active_name = f'{SLUG}{suffix}'
        _seed_queried_epic(plan_context)
        _plant_overlapping_spec(plan_context, _epic_dir(plan_context, active_name))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert not _archived_epic_dir(plan_context, active_name).exists(), (
            'the control is only load-bearing when the dated name lives in the ACTIVE root alone'
        )
        _assert_still_enumerated_and_compared(result, active_name)

    @pytest.mark.parametrize('suffix', _DATED_SNAPSHOT_SUFFIXES, ids=_DATED_SNAPSHOT_SUFFIX_IDS)
    def test_an_archived_only_queried_slug_keeps_its_dated_neighbour(self, plan_context, suffix):
        # The queried slug has NO live tree, so there is no live corpus for the
        # dated neighbour to be a stale copy of — the exclusion's second condition.
        dated_neighbour = f'{SLUG}{suffix}'
        _seed_queried_epic(plan_context, archived_only=True)
        _plant_overlapping_spec(plan_context, _archived_epic_dir(plan_context, dated_neighbour))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert not _epic_dir(plan_context).exists(), (
            'the control is only load-bearing when the queried slug has no tree in the ACTIVE root'
        )
        assert result['specs_total'] == 1, 'the archived own corpus did not materialize'
        _assert_still_enumerated_and_compared(result, dated_neighbour)


def _write_sentinel_plan_dir(plan_context) -> None:
    """Materialize the plan-less sentinel's directory, named through the constant.

    Only the ``status.json`` that makes the active-plan walk admit a directory is
    written: the sentinel has no request and never declares a footprint, which is
    exactly why it can only ever be an indeterminate candidate.
    """
    plan_dir = plan_context.plan_dir_for(NO_PLAN_SENTINEL)
    (plan_dir / 'status.json').write_text(json.dumps({'plan_id': NO_PLAN_SENTINEL}), encoding='utf-8')


def _active_plan_names(plan_context) -> list:
    """Every directory of the fixture plan store the active-plan walk admits."""
    return sorted(path.parent.name for path in Path(plan_context.plans_dir).glob('*/status.json'))


class TestCrossCheckExcludesTheSentinelPlanDirectory:
    """The plan-less sentinel is skipped by id — never by an empty path set."""

    def test_should_exclude_a_store_holding_only_the_sentinel(self, plan_context):
        # Positive control. The own spec is declarative, so the sentinel is the
        # ONLY thing that could hold the comparison indeterminate.
        _seed_queried_epic(plan_context)
        _write_sentinel_plan_dir(plan_context)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _active_plan_names(plan_context) == [NO_PLAN_SENTINEL], (
            'the control is only load-bearing when the sentinel is the sole admitted directory'
        )
        assert result['status'] == 'success'
        assert result['excluded_sentinel_plan_count'] == 1
        assert result['plans_scanned'] == 0
        assert _candidate_population(result)[CANDIDATE_KIND_LIVE_PLAN] == 0
        tally = _candidate_tally(result)
        assert CANDIDATE_DERIVATION_STATES, 'an empty state vocabulary would make the tally sweep below vacuous'
        assert {state: tally[(CANDIDATE_KIND_LIVE_PLAN, state)] for state in CANDIDATE_DERIVATION_STATES} == (
            dict.fromkeys(CANDIDATE_DERIVATION_STATES, 0)
        ), 'the sentinel still contributes to the live-plan tally'
        assert result['live_indeterminate_plans'] == []
        assert result['live_plan_surfaces'] == []
        assert result['candidates_indeterminate'] == 0, 'the sentinel was still scanned'
        assert _gate_population(result)[CANDIDATE_KIND_LIVE_PLAN] == 0
        assert result['gate_candidates_indeterminate'] == 0, 'the sentinel still holds the comparison indeterminate'
        assert result['candidate_comparison_determinate'] is True

    def test_a_real_unfootprinted_plan_beside_the_sentinel_is_still_indeterminate(self, plan_context):
        # Negative control. The real plan and the sentinel BOTH have an empty
        # path set, so an exclusion keyed on that instead of on the id would
        # drop the real plan too — and hide exactly the pre-footprint plan the
        # indeterminate reading exists to name.
        _seed_queried_epic(plan_context)
        _write_sentinel_plan_dir(plan_context)
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _active_plan_names(plan_context) == sorted([NO_PLAN_SENTINEL, LIVE_PLAN_ID]), (
            'both plan-store directories must be admitted by the walk for the pair to discriminate'
        )
        assert result['excluded_sentinel_plan_count'] == 1
        assert result['plans_scanned'] == 1
        assert result['live_indeterminate_plans'] == [LIVE_PLAN_ID]
        assert result['live_plan_surfaces'] == [
            {'plan': LIVE_PLAN_ID, 'comparable': False, 'surface_source': LIVE_SURFACE_NONE}
        ]
        assert _candidate_population(result)[CANDIDATE_KIND_LIVE_PLAN] == 1
        assert _candidate_tally(result)[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_INDETERMINATE)] == 1
        assert _gate_tally(result)[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_INDETERMINATE)] == 1
        assert result['gate_candidates_indeterminate'] == 1
        assert result['candidate_comparison_determinate'] is False

    def test_a_store_without_the_sentinel_reports_a_stated_zero(self, plan_context):
        # Negative control on the COUNT: the key is published on every successful
        # call, so "nothing was excluded" is a stated zero rather than an absent
        # key — asserted beside a non-empty live population, never an empty one.
        _seed_queried_epic(plan_context)
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _active_plan_names(plan_context) == [LIVE_PLAN_ID]
        assert result['excluded_sentinel_plan_count'] == 0
        assert result['plans_scanned'] == 1, 'the live population must be non-empty for the zero to mean anything'
        assert result['excluded_self_snapshot_count'] == 0
        assert result['excluded_self_snapshots'] == []


# =============================================================================
# corpus cross-check — the launch-gate population
# =============================================================================
#
# The scan population above is everything the cross-check read. The GATE
# population is the part of it that can still collide with a plan about to be
# launched: a spec on a ``launched`` or ``running`` row, anything that could not
# be read, and every live plan. Every other spec is counted under exactly one
# declared exclusion reason, so an exclusion is never silent.
#
# The filter fails closed, and every control below is a matched pair for that
# reason: the readable, joinable spec that IS excluded rides beside the same
# spec with one thing made unreadable, which must put it back in the gate
# population. An exclusion asserted alone would also be satisfied by a filter
# that excluded everything.

#: The row id :data:`_PLANTED_SPEC` joins under the exact-or-prefix rule.
_GATE_ROW_ID = 'PLAN-77'

#: Bytes no spec or ledger reader can decode.
_UNDECODABLE = b'\xff\xfe \xff'

#: Text that is not a JSON document — a merge-conflict marker, the shape an
#: unreadable ledger file takes in practice.
_NOT_JSON = '<<<<<<< ours\n'


def _gate_population(result: Any) -> dict:
    """``{candidate_kind: population}`` over the gate population."""
    return {row['candidate_kind']: row['population'] for row in result['gate_population']}


def _gate_excluded(result: Any) -> dict:
    """``{(candidate_kind, reason): count}`` over the published exclusion rows."""
    return {(row['candidate_kind'], row['reason']): row['count'] for row in result['gate_excluded']}


def _gate_tally(result: Any) -> dict:
    """``{(candidate_kind, derivation_status): count}`` over the gate population."""
    return {
        (row['candidate_kind'], row['derivation_status']): row['count']
        for row in result['gate_candidate_derivation_states']
    }


def _comparisons(result: Any) -> dict:
    """``{spec: row}`` over the per-spec comparison rows."""
    return {row['spec']: row for row in result['spec_comparisons']}


def _excluded_for(result: Any, kind: str) -> dict:
    """``{reason: count}`` for one candidate kind, over the WHOLE reason vocabulary."""
    excluded = _gate_excluded(result)
    return {reason: excluded[(kind, reason)] for reason in GATE_EXCLUSION_REASONS}


def _only(reason: str) -> dict:
    """The per-reason counts of a kind holding exactly ONE spec, excluded under ``reason``."""
    return {member: int(member == reason) for member in GATE_EXCLUSION_REASONS}


_NO_EXCLUSION = dict.fromkeys(GATE_EXCLUSION_REASONS, 0)


def _seed_gate_sibling(
    plan_context,
    status: str = 'shipped',
    *,
    phase: str = 'orchestrating',
    archived: bool = False,
    surface_lines: list | None = None,
    objective: str = 'Fixture objective.',
    slug: str | None = None,
) -> Path:
    """Seed ONE sibling epic holding ONE spec on ONE row; return the epic tree.

    The spec is :data:`_PLANTED_SPEC` on row :data:`_GATE_ROW_ID`. With the
    default surface it declares nothing comparable, so whenever it is a gate
    candidate it is an indeterminate one — which is what makes
    ``gate_candidates_indeterminate`` move with the gate decision. ``slug``
    names the epic when a fixture needs more than one sibling in a store root.
    """
    if archived:
        epic_dir = _archived_epic_dir(plan_context, slug or ARCHIVED_SLUG)
    else:
        epic_dir = _epic_dir(plan_context, slug or SIBLING_SLUG)
    _write_status(plan_context, [_row(_GATE_ROW_ID, status=status)], phase=phase, epic_dir=epic_dir)
    _write_spec(plan_context, _PLANTED_SPEC, epic_dir=epic_dir, surface_lines=surface_lines, objective=objective)
    return epic_dir


def _row_file(epic_dir: Path, plan_id: str = _GATE_ROW_ID) -> Path:
    return epic_dir / 'queue' / f'{plan_id}.json'


def _set_row_status(epic_dir: Path, status: str, plan_id: str = _GATE_ROW_ID) -> None:
    """Rewrite one row file's ``status`` in place, leaving every other field."""
    path = _row_file(epic_dir, plan_id)
    row = json.loads(path.read_text(encoding='utf-8'))
    row['status'] = status
    path.write_text(json.dumps(row), encoding='utf-8')


def _break_row_file(epic_dir: Path) -> None:
    _row_file(epic_dir).write_text(_NOT_JSON, encoding='utf-8')


def _set_status_outside_the_vocabulary(epic_dir: Path) -> None:
    status = 'fixture-unknown-status'
    assert status not in VALID_STATUS_VOCABULARY, 'the control needs a status the vocabulary does not hold'
    _set_row_status(epic_dir, status)


def _remove_row_file(epic_dir: Path) -> None:
    _row_file(epic_dir).unlink()


def _add_second_joining_row(epic_dir: Path) -> None:
    # The spec stem itself is a second id the exact-or-prefix rule joins, so
    # the spec now has two rows and neither can be taken as its status.
    plan_id = Path(_PLANTED_SPEC).stem
    _row_file(epic_dir, plan_id).write_text(json.dumps({**_row(plan_id, status='shipped'), 'seq': 2}), encoding='utf-8')


def _make_queue_unlistable(epic_dir: Path) -> None:
    queue = epic_dir / 'queue'
    _row_file(epic_dir).unlink()
    queue.rmdir()
    queue.write_text('not a directory', encoding='utf-8')


def _break_header(epic_dir: Path) -> None:
    (epic_dir / 'status.json').write_text(_NOT_JSON, encoding='utf-8')


def _drop_header_phase(epic_dir: Path) -> None:
    path = epic_dir / 'status.json'
    header = json.loads(path.read_text(encoding='utf-8'))
    del header['phase']
    path.write_text(json.dumps(header), encoding='utf-8')


#: ``(id, mutation, unread cause)`` — one entry per way the filter can fail to
#: establish a reason for a readable spec in an active sibling epic, with the
#: cause the refusal must name. Each mutation is applied to a fixture whose spec
#: is otherwise excluded as ``row_terminal``.
_GATE_FAIL_CLOSED_CASES = (
    ('unreadable-row-file', _break_row_file, _orch.GATE_UNREAD_ROW_FILE),
    ('status-outside-vocabulary', _set_status_outside_the_vocabulary, _orch.GATE_UNREAD_ROW_STATUS),
    ('spec-with-no-row', _remove_row_file, _orch.GATE_UNREAD_ROW_MISSING),
    ('spec-joining-two-rows', _add_second_joining_row, _orch.GATE_UNREAD_ROW_AMBIGUOUS),
    ('unlistable-queue', _make_queue_unlistable, _orch.GATE_UNREAD_QUEUE),
    ('unreadable-header', _break_header, _orch.GATE_UNREAD_EPIC_STATUS),
    ('header-without-phase', _drop_header_phase, _orch.GATE_UNREAD_EPIC_STATUS),
)
assert _GATE_FAIL_CLOSED_CASES, '_GATE_FAIL_CLOSED_CASES must not be empty'

#: Every legal row status, with the gate outcome a readable sibling spec on that
#: row owes: an exclusion reason, or ``None`` for a gate candidate. Written out
#: rather than derived, so the table is an independent statement of the rule;
#: the coverage test below fails when the vocabulary gains a status this table
#: does not decide.
_GATE_OUTCOME_BY_ROW_STATUS = {
    'staged': GATE_EXCLUDED_ROW_NOT_IN_FLIGHT,
    'parked': GATE_EXCLUDED_ROW_NOT_IN_FLIGHT,
    'launched': None,
    'running': None,
    'shipped': GATE_EXCLUDED_ROW_TERMINAL,
    'landed': GATE_EXCLUDED_ROW_TERMINAL,
    'superseded': GATE_EXCLUDED_ROW_TERMINAL,
    'transferred': GATE_EXCLUDED_ROW_TERMINAL,
    'retired': GATE_EXCLUDED_ROW_TERMINAL,
    'resolved': GATE_EXCLUDED_ROW_TERMINAL,
}
assert _GATE_OUTCOME_BY_ROW_STATUS, '_GATE_OUTCOME_BY_ROW_STATUS must not be empty'

#: ``(id, row status, header phase, archived root?, exclusion reason)`` — the five
#: placements at which a READABLE sibling spec is excluded, each under the reason
#: named. The same spec made unreadable must be a gate candidate at every one.
_UNREADABLE_SPEC_PLACEMENTS = (
    ('active-staged-row', 'staged', 'orchestrating', False, GATE_EXCLUDED_ROW_NOT_IN_FLIGHT),
    ('active-parked-row', 'parked', 'orchestrating', False, GATE_EXCLUDED_ROW_NOT_IN_FLIGHT),
    ('active-shipped-row', 'shipped', 'orchestrating', False, GATE_EXCLUDED_ROW_TERMINAL),
    ('active-closed-epic', 'launched', 'closed', False, GATE_EXCLUDED_EPIC_CLOSED),
    ('archived-root', 'launched', 'orchestrating', True, GATE_EXCLUDED_EPIC_ARCHIVED),
)
assert _UNREADABLE_SPEC_PLACEMENTS, '_UNREADABLE_SPEC_PLACEMENTS must not be empty'

#: ``(row status, exclusion reason)`` for the own corpus — the two row reasons,
#: which are the only ones an own spec can be excluded under.
_OWN_ROW_EXCLUSIONS = (
    ('staged', GATE_EXCLUDED_ROW_NOT_IN_FLIGHT),
    ('superseded', GATE_EXCLUDED_ROW_TERMINAL),
)
assert _OWN_ROW_EXCLUSIONS, '_OWN_ROW_EXCLUSIONS must not be empty'


class TestGateVocabulary:
    """The two gate vocabularies, and the cross-product the payload publishes."""

    def test_the_in_flight_statuses_are_live_statuses(self):
        assert IN_FLIGHT_PLAN_STATUSES == ('launched', 'running')
        assert set(IN_FLIGHT_PLAN_STATUSES) <= set(LIVE_PLAN_STATUSES)

    def test_the_exclusion_reasons_are_declared_in_evaluation_order(self):
        assert GATE_EXCLUSION_REASONS == ('epic_archived', 'epic_closed', 'row_terminal', 'row_not_in_flight')

    def test_the_outcome_table_decides_every_legal_status(self):
        # Coverage guard for the parametrization below: a status added to the
        # vocabulary without a row here fails loudly instead of going unexercised.
        assert set(_GATE_OUTCOME_BY_ROW_STATUS) == set(VALID_STATUS_VOCABULARY)

    def test_gate_excluded_spans_the_whole_cross_product_in_declared_order(self, plan_context):
        # One sibling spec on a shipped row and one own spec on a staged row:
        # two populated cells, ten unpopulated ones that must still be present.
        _seed_queried_epic(plan_context)
        _seed_gate_sibling(plan_context, 'shipped')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['status'] == 'success'
        assert [(row['candidate_kind'], row['reason']) for row in result['gate_excluded']] == [
            (kind, reason) for kind in CANDIDATE_KINDS for reason in GATE_EXCLUSION_REASONS
        ]
        populated = {
            (CANDIDATE_KIND_SIBLING_EPIC_SPEC, GATE_EXCLUDED_ROW_TERMINAL): 1,
            (CANDIDATE_KIND_CORPUS_SPEC, GATE_EXCLUDED_ROW_NOT_IN_FLIGHT): 1,
        }
        excluded = _gate_excluded(result)
        assert {cell: count for cell, count in excluded.items() if count} == populated
        assert all(isinstance(count, int) for count in excluded.values()), 'an unpopulated cell must be a stated zero'
        assert result['gate_excluded_total'] == sum(populated.values())

    def test_the_gate_tally_spans_the_whole_kind_by_state_cross_product(self, plan_context):
        _seed_queried_epic(plan_context)
        _seed_gate_sibling(plan_context, 'launched')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        rows = result['gate_candidate_derivation_states']
        assert [(row['candidate_kind'], row['derivation_status']) for row in rows] == [
            (kind, state) for kind in CANDIDATE_KINDS for state in CANDIDATE_DERIVATION_STATES
        ]
        assert [row['candidate_kind'] for row in result['gate_population']] == list(CANDIDATE_KINDS)
        assert sum(row['count'] for row in rows) == sum(_gate_population(result).values()) == 1


class TestGateRowReasons:
    """A readable sibling spec in an active, open epic is decided by its row status."""

    def test_a_non_comparable_spec_on_a_shipped_row_is_excluded_as_terminal(self, plan_context):
        _seed_queried_epic(plan_context)
        _seed_gate_sibling(plan_context, 'shipped')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _candidate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 1, 'the sibling did not materialize'
        assert _candidate_tally(result)[(CANDIDATE_KIND_SIBLING_EPIC_SPEC, CANDIDATE_INDETERMINATE)] == 1, (
            'the control is only load-bearing when the excluded spec would otherwise be indeterminate'
        )
        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _only(GATE_EXCLUDED_ROW_TERMINAL)
        assert _gate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 0
        assert result['gate_candidates_indeterminate'] == 0

    @pytest.mark.parametrize(
        'mutate',
        [case[1] for case in _GATE_FAIL_CLOSED_CASES],
        ids=[case[0] for case in _GATE_FAIL_CLOSED_CASES],
    )
    def test_a_spec_whose_reason_cannot_be_established_stays_a_gate_candidate(self, plan_context, mutate):
        # The matched pair in one test: the fixture is first shown to exclude
        # the spec, so the mutation alone is what brings it back.
        _seed_queried_epic(plan_context)
        epic_dir = _seed_gate_sibling(plan_context, 'shipped')
        excluded = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)
        assert _excluded_for(excluded, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _only(GATE_EXCLUDED_ROW_TERMINAL)

        mutate(epic_dir)
        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _candidate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 1, 'the sibling spec was lost'
        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _NO_EXCLUSION
        assert _gate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 1
        assert result['gate_candidates_indeterminate'] == 1

    @pytest.mark.parametrize(
        ('status', 'reason'),
        sorted(_GATE_OUTCOME_BY_ROW_STATUS.items()),
        ids=sorted(_GATE_OUTCOME_BY_ROW_STATUS),
    )
    def test_the_row_status_decides_the_gate_outcome(self, plan_context, status, reason):
        _seed_queried_epic(plan_context)
        _seed_gate_sibling(plan_context, status)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        in_gate = reason is None
        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == (_NO_EXCLUSION if in_gate else _only(reason))
        assert _gate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == int(in_gate)
        assert result['gate_candidates_indeterminate'] == int(in_gate)


class TestGateEpicReasons:
    """A sibling epic's location and phase exclude its readable specs before any row is read."""

    def test_a_closed_active_epic_excludes_a_spec_on_an_in_flight_row(self, plan_context):
        # The row is ``launched``, so only the epic's phase can exclude the spec.
        _seed_queried_epic(plan_context)
        _seed_gate_sibling(plan_context, 'launched', phase='closed')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _only(GATE_EXCLUDED_EPIC_CLOSED)
        assert result['gate_candidates_indeterminate'] == 0

    def test_the_same_spec_in_an_open_epic_is_a_gate_candidate(self, plan_context):
        # Matched control for both epic reasons: active root, open phase.
        _seed_queried_epic(plan_context)
        _seed_gate_sibling(plan_context, 'launched')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _NO_EXCLUSION
        assert _gate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 1
        assert result['gate_candidates_indeterminate'] == 1

    def test_the_archived_root_excludes_a_spec_on_an_in_flight_row(self, plan_context):
        _seed_queried_epic(plan_context)
        _seed_gate_sibling(plan_context, 'launched', archived=True)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _only(GATE_EXCLUDED_EPIC_ARCHIVED)
        assert result['gate_candidates_indeterminate'] == 0

    def test_the_archived_location_holds_when_the_ledger_cannot_be_read(self, plan_context):
        # A readable spec under the archived root is ``epic_archived`` whatever
        # else in that epic can or cannot be read: the location needs no file.
        _seed_queried_epic(plan_context)
        epic_dir = _seed_gate_sibling(plan_context, 'launched', archived=True)
        _break_header(epic_dir)
        _break_row_file(epic_dir)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _only(GATE_EXCLUDED_EPIC_ARCHIVED)
        assert result['gate_candidates_indeterminate'] == 0


class TestGateUnreadableSpecFile:
    """An unreadable spec file is a gate candidate wherever it sits."""

    @pytest.mark.parametrize(
        ('status', 'phase', 'archived', 'reason'),
        [case[1:] for case in _UNREADABLE_SPEC_PLACEMENTS],
        ids=[case[0] for case in _UNREADABLE_SPEC_PLACEMENTS],
    )
    def test_no_placement_shelters_an_unreadable_sibling_spec(self, plan_context, status, phase, archived, reason):
        _seed_queried_epic(plan_context)
        epic_dir = _seed_gate_sibling(plan_context, status, phase=phase, archived=archived)
        readable = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)
        assert _excluded_for(readable, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _only(reason)
        assert readable['gate_candidates_indeterminate'] == 0

        (epic_dir / 'plans' / _PLANTED_SPEC).write_bytes(_UNDECODABLE)
        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _candidate_tally(result)[(CANDIDATE_KIND_SIBLING_EPIC_SPEC, CANDIDATE_UNREADABLE)] == 1, (
            'the spec file was not read as unreadable'
        )
        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _NO_EXCLUSION
        assert _gate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 1
        assert result['gate_candidates_indeterminate'] == 1

    @pytest.mark.parametrize(('status', 'reason'), _OWN_ROW_EXCLUSIONS, ids=[case[0] for case in _OWN_ROW_EXCLUSIONS])
    def test_no_row_status_shelters_an_unreadable_own_spec(self, plan_context, status, reason):
        _write_status(plan_context, [_row('PLAN-01', status=status)])
        spec = _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        readable = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)
        assert _excluded_for(readable, CANDIDATE_KIND_CORPUS_SPEC) == _only(reason)
        assert _gate_population(readable)[CANDIDATE_KIND_CORPUS_SPEC] == 0

        spec.write_bytes(_UNDECODABLE)
        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['specs_total'] == 1, 'the own spec was lost'
        assert _excluded_for(result, CANDIDATE_KIND_CORPUS_SPEC) == _NO_EXCLUSION
        assert _gate_population(result)[CANDIDATE_KIND_CORPUS_SPEC] == 1
        assert result['gate_candidates_indeterminate'] == 1


class TestGateOwnCorpusAndLivePlans:
    """The own corpus takes the row reasons only, and a live plan is never excluded."""

    def test_the_queried_epics_own_phase_is_not_an_exclusion_reason(self, plan_context):
        # A closed queried epic with a running row: the phase that would exclude
        # a SIBLING spec leaves the own spec in the gate population.
        _write_status(plan_context, [_row('PLAN-01', status='running')], phase='closed')
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _excluded_for(result, CANDIDATE_KIND_CORPUS_SPEC) == _NO_EXCLUSION
        assert _gate_population(result)[CANDIDATE_KIND_CORPUS_SPEC] == 1

    def test_the_queried_epics_own_location_is_not_an_exclusion_reason(self, plan_context):
        # An archived epic queried directly, its spec on a running row: the
        # location that would exclude a SIBLING spec leaves the own spec in.
        own_dir = _archived_epic_dir(plan_context, SLUG)
        _write_status(plan_context, [_row('PLAN-01', status='running')], epic_dir=own_dir)
        _write_spec(plan_context, 'PLAN-01-alpha.md', epic_dir=own_dir, surface_lines=_surface(SHARED_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert not _epic_dir(plan_context).exists(), 'the control needs the queried slug in the archived root alone'
        assert result['specs_total'] == 1, 'the archived own corpus did not materialize'
        assert _excluded_for(result, CANDIDATE_KIND_CORPUS_SPEC) == _NO_EXCLUSION
        assert _gate_population(result)[CANDIDATE_KIND_CORPUS_SPEC] == 1

    def test_every_live_plan_is_a_gate_candidate(self, plan_context):
        _seed_queried_epic(plan_context)
        _write_live_plan(plan_context, 'fixture-live-unmeasured', affected_files=[])
        _write_live_plan(plan_context, 'fixture-live-comparable', affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _candidate_population(result)[CANDIDATE_KIND_LIVE_PLAN] == 2, 'the live plans did not materialize'
        assert _gate_population(result)[CANDIDATE_KIND_LIVE_PLAN] == 2
        assert _excluded_for(result, CANDIDATE_KIND_LIVE_PLAN) == _NO_EXCLUSION
        assert result['gate_candidates_indeterminate'] == 1, 'only the unmeasured live plan is indeterminate'


class TestGatePopulationReconcilesWithTheScan:
    """The gate keys are added beside the scan keys and never change them."""

    def test_gate_population_plus_exclusions_equals_the_scan_population(self, plan_context):
        # A mixed store: own specs in and out of flight, an active sibling with
        # an excluded and an in-flight spec, an archived sibling, and a live plan.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='running')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_surface(OTHER_PATH))
        sibling_dir = _epic_dir(plan_context, SIBLING_SLUG)
        _write_status(
            plan_context,
            [_row('PLAN-77', status='shipped'), _row('PLAN-78', status='launched')],
            epic_dir=sibling_dir,
        )
        _write_spec(plan_context, 'PLAN-77-sibling.md', epic_dir=sibling_dir)
        _write_spec(plan_context, 'PLAN-78-sibling.md', epic_dir=sibling_dir)
        _seed_gate_sibling(plan_context, 'launched', archived=True)
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        scan = _candidate_population(result)
        gate = _gate_population(result)
        assert scan[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 3, 'the sibling specs did not materialize'
        assert scan[CANDIDATE_KIND_CORPUS_SPEC] == 2, 'the own specs did not materialize'
        for kind in CANDIDATE_KINDS:
            assert gate[kind] + sum(_excluded_for(result, kind).values()) == scan[kind], (
                f'{kind}: every scanned candidate must be a gate candidate or counted under one reason'
            )
        assert gate[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 1
        assert gate[CANDIDATE_KIND_CORPUS_SPEC] == 1
        assert result['gate_excluded_total'] == 3

    def test_the_match_lists_do_not_move_with_the_row_status(self, plan_context):
        # A comparable sibling spec that both overlaps the own spec's surface and
        # cites its pointer, on a shipped row and then on a launched one. The
        # duplicate-work read is over the scan population, so neither list moves.
        _seed_queried_epic(plan_context)
        epic_dir = _seed_gate_sibling(
            plan_context,
            'shipped',
            surface_lines=_surface(SHARED_PATH),
            objective=f'Follows {_pointer("PLAN-01-alpha.md")}.',
        )
        shipped = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        _set_row_status(epic_dir, 'launched')
        launched = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert shipped['file_overlap_matches'], 'the overlap row did not materialize'
        assert shipped['source_origin_matches'], 'the origin row did not materialize'
        assert launched['file_overlap_matches'] == shipped['file_overlap_matches']
        assert launched['source_origin_matches'] == shipped['source_origin_matches']
        assert _gate_population(shipped)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 0
        assert _gate_population(launched)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 1, (
            'the row status must have moved the gate population, or the equality above proves nothing'
        )


# =============================================================================
# corpus cross-check — the per-spec comparison rows
# =============================================================================
#
# The launch verdict is one row per own spec. A row is refused by the gate
# candidates THAT spec was not compared against — never by a spec the gate left
# out, and never by the spec itself. Each refusal below therefore rides with the
# fixture in which the same non-comparable candidate is sheltered by an
# exclusion reason and refuses nothing.

OVERLAP_PROMPT_MIN_SHARED_FILES = _orch.OVERLAP_PROMPT_MIN_SHARED_FILES

#: The columns one ``spec_comparisons[]`` row carries.
_COMPARISON_COLUMNS = {
    'spec',
    'comparison_determinate',
    'blocking_candidate_count',
    'blocking_candidates',
    'reason',
    'gate_overlap_count',
    'max_shared_file_count',
    'overlap_prompt_required',
}

_CLOSED_SIBLING_SLUG = 'fixture-closed-epic'

#: A surface the reader classifies ``derived`` — read, and not comparable.
_DERIVED_SURFACE = ['- DERIVED from the plans this one supersedes.']


def _blocking(row: dict) -> list:
    """The ``{kind}:{name}:{state}`` entries one row names, as a list."""
    joined = row['blocking_candidates']
    return joined.split(_orch._OVERLAP_JOIN) if joined else []


def _entry(kind: str, name: str, state: str) -> str:
    return f'{kind}:{name}:{state}'


def _seed_two_own_specs(plan_context) -> None:
    """Two declarative own specs on staged rows — neither is a gate candidate."""
    _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
    _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
    _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_surface(OTHER_PATH))


def _seed_sheltered_siblings(plan_context) -> Path:
    """Three readable, non-comparable sibling specs, each left out of the gate.

    One on a terminal row in an open active epic, one on an in-flight row in a
    closed active epic, one on an in-flight row under the archived root. Returns
    the archived epic tree, whose spec the unreadable variant breaks.
    """
    _seed_two_own_specs(plan_context)
    _seed_gate_sibling(plan_context, 'shipped')
    _seed_gate_sibling(
        plan_context, 'launched', phase='closed', slug=_CLOSED_SIBLING_SLUG, surface_lines=_DERIVED_SURFACE
    )
    return _seed_gate_sibling(plan_context, 'launched', archived=True)


def _seed_sheltered_siblings_with_one_unreadable(plan_context) -> None:
    archived_dir = _seed_sheltered_siblings(plan_context)
    (archived_dir / 'plans' / _PLANTED_SPEC).write_bytes(_UNDECODABLE)


def _seed_one_in_flight_sibling(plan_context) -> None:
    _seed_two_own_specs(plan_context)
    _seed_gate_sibling(plan_context, 'launched')


#: ``(id, fixture builder, roll-up)`` — fixtures whose blocking candidate is a
#: sibling, spanning both values of the verdict.
_ROLL_UP_FIXTURES = (
    ('sheltered-siblings', _seed_sheltered_siblings, True),
    ('archived-sibling-unreadable', _seed_sheltered_siblings_with_one_unreadable, False),
    ('in-flight-sibling', _seed_one_in_flight_sibling, False),
)
assert _ROLL_UP_FIXTURES, '_ROLL_UP_FIXTURES must not be empty'
assert {case[2] for case in _ROLL_UP_FIXTURES} == {True, False}, 'the identity must be asserted over both verdicts'


class TestSpecComparisonRows:
    """One row per own spec, refused only by the gate candidates it was not compared against."""

    def test_the_prompt_threshold_is_two_shared_files(self):
        assert OVERLAP_PROMPT_MIN_SHARED_FILES == 2

    def test_every_row_carries_the_declared_columns(self, plan_context):
        _seed_two_own_specs(plan_context)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert [row['spec'] for row in result['spec_comparisons']] == ['PLAN-01-alpha.md', 'PLAN-02-beta.md']
        for row in result['spec_comparisons']:
            assert set(row) == _COMPARISON_COLUMNS

    def test_an_in_flight_non_comparable_sibling_refuses_every_own_row(self, plan_context):
        _seed_one_in_flight_sibling(plan_context)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        name = f'{SIBLING_SLUG}/{_PLANTED_SPEC}'
        rows = result['spec_comparisons']
        assert len(rows) == 2, 'the own corpus did not materialize'
        for row in rows:
            assert row['comparison_determinate'] is False
            assert row['blocking_candidate_count'] == 1
            assert _blocking(row) == [_entry(CANDIDATE_KIND_SIBLING_EPIC_SPEC, name, CANDIDATE_INDETERMINATE)]
            assert name in row['reason']
            assert CANDIDATE_INDETERMINATE in row['reason']
        assert result['candidate_comparison_determinate'] is False

    def test_readable_non_comparable_siblings_left_out_of_the_gate_refuse_nothing(self, plan_context):
        _seed_sheltered_siblings(plan_context)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _candidate_tally(result)[(CANDIDATE_KIND_SIBLING_EPIC_SPEC, CANDIDATE_INDETERMINATE)] == 3, (
            'the control needs three siblings the scan could not compare'
        )
        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == {
            GATE_EXCLUDED_EPIC_ARCHIVED: 1,
            GATE_EXCLUDED_EPIC_CLOSED: 1,
            GATE_EXCLUDED_ROW_TERMINAL: 1,
            GATE_EXCLUDED_ROW_NOT_IN_FLIGHT: 0,
        }
        rows = result['spec_comparisons']
        assert len(rows) == 2, 'the own corpus did not materialize'
        for row in rows:
            assert row['comparison_determinate'] is True
            assert row['blocking_candidate_count'] == 0
            assert row['blocking_candidates'] == ''
        assert result['candidate_comparison_determinate'] is True

    def test_an_unreadable_archived_sibling_spec_refuses_every_own_row(self, plan_context):
        # The same fixture as the control above with ONE spec made unreadable:
        # the archived location shelters a readable spec, never an unreadable one.
        _seed_sheltered_siblings_with_one_unreadable(plan_context)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        name = f'{ARCHIVED_SLUG}/{_PLANTED_SPEC}'
        rows = result['spec_comparisons']
        assert len(rows) == 2, 'the own corpus did not materialize'
        for row in rows:
            assert row['comparison_determinate'] is False
            assert _blocking(row) == [_entry(CANDIDATE_KIND_SIBLING_EPIC_SPEC, name, CANDIDATE_UNREADABLE)]
        assert result['candidate_comparison_determinate'] is False

    @pytest.mark.parametrize(
        ('seed', 'roll_up'),
        [case[1:] for case in _ROLL_UP_FIXTURES],
        ids=[case[0] for case in _ROLL_UP_FIXTURES],
    )
    def test_the_roll_up_agrees_with_the_rows_when_a_sibling_blocks(self, plan_context, seed, roll_up):
        seed(plan_context)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        rows = result['spec_comparisons']
        assert rows, 'a conjunction over no rows would hold vacuously'
        assert result['candidate_comparison_determinate'] is roll_up
        assert result['candidate_comparison_determinate'] == all(row['comparison_determinate'] for row in rows)
        assert result['candidate_comparison_determinate'] == (result['gate_candidates_indeterminate'] == 0)
        assert (result['candidate_indeterminate_reason'] == '') == result['candidate_comparison_determinate']
        for row in rows:
            assert (row['reason'] == '') == row['comparison_determinate']
            assert (row['blocking_candidate_count'] == 0) == row['comparison_determinate']

    def test_an_unreadable_own_spec_has_a_row_and_never_names_itself(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02'), _row('PLAN-03')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        broken = _write_spec(plan_context, 'PLAN-02-broken.md')
        broken.write_bytes(_UNDECODABLE)
        _write_spec(plan_context, 'PLAN-03-gamma.md', surface_lines=_surface(OTHER_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        rows = _comparisons(result)
        assert result['specs_total'] == 3, 'the own corpus did not materialize'
        assert len(result['spec_comparisons']) == result['specs_total']
        entry = _entry(CANDIDATE_KIND_CORPUS_SPEC, 'PLAN-02-broken.md', CANDIDATE_UNREADABLE)
        for spec in ('PLAN-01-alpha.md', 'PLAN-03-gamma.md'):
            assert _blocking(rows[spec]) == [entry]
            assert rows[spec]['comparison_determinate'] is False
        assert _blocking(rows['PLAN-02-broken.md']) == [], 'a spec is never its own blocking candidate'
        assert rows['PLAN-02-broken.md']['comparison_determinate'] is True

    def test_two_staged_own_specs_do_not_refuse_each_other(self, plan_context):
        # One of the two declares nothing comparable. It is refused on its own
        # account by the surface conjunct; it does not refuse the other one.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(plan_context, 'PLAN-02-beta.md')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _candidate_tally(result)[(CANDIDATE_KIND_CORPUS_SPEC, CANDIDATE_INDETERMINATE)] == 1, (
            'the control needs one own spec the scan could not compare'
        )
        assert sum(_gate_population(result).values()) == 0, 'the control needs an empty gate population'
        assert [row['comparison_determinate'] for row in result['spec_comparisons']] == [True, True]
        assert result['candidate_comparison_determinate'] is True


class TestGateOverlapMatches:
    """The gate reads the overlap rows whose candidate is a gate candidate, row for row."""

    def test_an_overlap_with_a_spec_on_a_shipped_row_stays_out_of_the_gate_rows(self, plan_context):
        _seed_queried_epic(plan_context)
        _seed_gate_sibling(plan_context, 'shipped', surface_lines=_surface(SHARED_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        name = f'{SIBLING_SLUG}/{_PLANTED_SPEC}'
        assert [row['candidate'] for row in result['file_overlap_matches']] == [name], (
            'the overlap must still reach the full list the duplicate-work read uses'
        )
        assert result['gate_overlap_matches'] == []
        row = _comparisons(result)['PLAN-01-alpha.md']
        assert row['gate_overlap_count'] == 0
        assert row['max_shared_file_count'] == 0
        assert row['overlap_prompt_required'] is False

    def test_the_same_overlap_on_a_launched_row_is_a_gate_row(self, plan_context):
        # Matched control: the subset is decided by the gate, not always empty.
        _seed_queried_epic(plan_context)
        _seed_gate_sibling(plan_context, 'launched', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['gate_overlap_matches'], 'the gate overlap row did not materialize'
        for gate_row in result['gate_overlap_matches']:
            assert gate_row in result['file_overlap_matches'], 'a gate row must be identical to its source row'
        assert [row['candidate'] for row in result['gate_overlap_matches']] == [f'{SIBLING_SLUG}/{_PLANTED_SPEC}']
        row = _comparisons(result)['PLAN-01-alpha.md']
        assert row['gate_overlap_count'] == 1
        assert row['max_shared_file_count'] == 1
        assert row['overlap_prompt_required'] is False, 'a single shared file never fires the prompt'
        assert row['comparison_determinate'] is True, 'a comparable overlapping candidate does not block'


# =============================================================================
# corpus cross-check — the surface source of a live plan
# =============================================================================
#
# A live plan is compared on its captured footprint. Before it has one it is
# compared on the declared surface of the ONE spec it was launched from, when
# that spec is readable and declarative; otherwise it stays indeterminate. The
# payload names the source per plan, so the three are never conflated.

LIVE_SURFACE_SOURCES = _orch.LIVE_SURFACE_SOURCES
LIVE_SURFACE_AFFECTED_FILES = _orch.LIVE_SURFACE_AFFECTED_FILES
LIVE_SURFACE_SOURCE_SPEC = _orch.LIVE_SURFACE_SOURCE_SPEC
LIVE_SURFACE_NONE = _orch.LIVE_SURFACE_NONE

#: The pointer a live plan's ``source_id`` carries to the sibling source spec.
_SOURCE_SPEC_POINTER = _pointer(_PLANTED_SPEC, slug=SIBLING_SLUG)


def _write_source_spec(plan_context, surface_lines: list | None) -> Path:
    """Write the sibling spec a live plan's ``source_id`` points at."""
    return _write_spec(
        plan_context, _PLANTED_SPEC, epic_dir=_epic_dir(plan_context, SIBLING_SLUG), surface_lines=surface_lines
    )


def _live_surfaces(result: Any) -> dict:
    """``{plan: row}`` over ``live_plan_surfaces[]``."""
    return {row['plan']: row for row in result['live_plan_surfaces']}


def _live_overlap_candidates(result: Any, field: str = 'file_overlap_matches') -> list:
    return [row['candidate'] for row in result[field] if row['candidate_kind'] == CANDIDATE_KIND_LIVE_PLAN]


def _write_no_source_spec(plan_context) -> None:
    """Leave the pointed-at spec file absent, with its epic tree present."""
    (_epic_dir(plan_context, SIBLING_SLUG) / 'plans').mkdir(parents=True)


def _write_non_comparable_source_spec(plan_context) -> None:
    _write_source_spec(plan_context, None)


def _write_unreadable_source_spec(plan_context) -> None:
    _write_source_spec(plan_context, _surface(SHARED_PATH)).write_bytes(_UNDECODABLE)


#: ``(id, seed)`` — the ways a pre-footprint plan's ``source_id`` pointer fails
#: to supply a surface. Each leaves the plan indeterminate.
_UNUSABLE_SOURCE_SPECS = (
    ('non-comparable-spec', _write_non_comparable_source_spec),
    ('missing-spec-file', _write_no_source_spec),
    ('unreadable-spec', _write_unreadable_source_spec),
)
assert _UNUSABLE_SOURCE_SPECS, '_UNUSABLE_SOURCE_SPECS must not be empty'


class TestLivePlanSurfaceSource:
    """A pre-footprint live plan is compared through its declarative source spec."""

    def test_the_source_vocabulary_is_declared_in_the_order_the_sources_are_tried(self):
        assert LIVE_SURFACE_SOURCES == ('affected_files', 'source_spec', 'none')

    def test_a_pre_footprint_plan_is_compared_on_its_declarative_source_spec(self, plan_context):
        _seed_queried_epic(plan_context)
        _write_source_spec(plan_context, _surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, source_id=_SOURCE_SPEC_POINTER, affected_files=[])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['live_plan_surfaces'] == [
            {'plan': LIVE_PLAN_ID, 'comparable': True, 'surface_source': LIVE_SURFACE_SOURCE_SPEC}
        ]
        assert result['live_indeterminate_plans'] == []
        assert _live_overlap_candidates(result) == [LIVE_PLAN_ID], (
            'the plan shares a path with the own spec through its source spec, so it must be scored'
        )
        assert _live_overlap_candidates(result, 'gate_overlap_matches') == [LIVE_PLAN_ID], (
            'a live plan is a gate candidate, so its overlap row is a gate row'
        )
        assert _gate_tally(result)[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_COMPARABLE)] == 1

    def test_a_pre_footprint_plan_with_no_source_id_stays_indeterminate(self, plan_context):
        # Matched control for the test above: the same empty footprint, with
        # nothing to compare the plan through.
        _seed_two_own_specs(plan_context)
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _live_surfaces(result)[LIVE_PLAN_ID] == {
            'plan': LIVE_PLAN_ID,
            'comparable': False,
            'surface_source': LIVE_SURFACE_NONE,
        }
        assert result['live_indeterminate_plans'] == [LIVE_PLAN_ID]
        rows = result['spec_comparisons']
        assert len(rows) == 2, 'the own corpus did not materialize'
        for row in rows:
            assert row['comparison_determinate'] is False
            assert _blocking(row) == [_entry(CANDIDATE_KIND_LIVE_PLAN, LIVE_PLAN_ID, CANDIDATE_INDETERMINATE)]

    @pytest.mark.parametrize(
        'seed',
        [case[1] for case in _UNUSABLE_SOURCE_SPECS],
        ids=[case[0] for case in _UNUSABLE_SOURCE_SPECS],
    )
    def test_an_unusable_source_spec_supplies_no_surface(self, plan_context, seed):
        _seed_queried_epic(plan_context)
        seed(plan_context)
        _write_live_plan(plan_context, LIVE_PLAN_ID, source_id=_SOURCE_SPEC_POINTER, affected_files=[])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _live_surfaces(result)[LIVE_PLAN_ID] == {
            'plan': LIVE_PLAN_ID,
            'comparable': False,
            'surface_source': LIVE_SURFACE_NONE,
        }
        assert result['live_indeterminate_plans'] == [LIVE_PLAN_ID]
        assert _live_overlap_candidates(result) == []
        assert _gate_tally(result)[(CANDIDATE_KIND_LIVE_PLAN, CANDIDATE_INDETERMINATE)] == 1

    def test_a_captured_footprint_wins_over_the_source_spec(self, plan_context):
        # The source spec declares the own spec's path; the footprint does not.
        # A plan compared on its footprint therefore forms no overlap row.
        _seed_queried_epic(plan_context)
        _write_source_spec(plan_context, _surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, source_id=_SOURCE_SPEC_POINTER, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _live_surfaces(result)[LIVE_PLAN_ID] == {
            'plan': LIVE_PLAN_ID,
            'comparable': True,
            'surface_source': LIVE_SURFACE_AFFECTED_FILES,
        }
        assert _live_overlap_candidates(result) == [], 'the plan was compared on its source spec, not its footprint'
        assert result['live_checked_and_clean'] == [LIVE_PLAN_ID]

    def test_every_row_names_a_declared_source(self, plan_context):
        # One plan per source, so the membership sweep ranges over the whole
        # vocabulary rather than over whichever source a single plan lands on.
        _seed_queried_epic(plan_context)
        _write_source_spec(plan_context, _surface(SHARED_PATH))
        _write_live_plan(plan_context, 'fixture-live-footprint', affected_files=[OTHER_PATH])
        _write_live_plan(plan_context, 'fixture-live-source-spec', source_id=_SOURCE_SPEC_POINTER, affected_files=[])
        _write_live_plan(plan_context, 'fixture-live-unmeasured', affected_files=[])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        sources = [row['surface_source'] for row in result['live_plan_surfaces']]
        assert len(sources) == 3, 'the live plans did not materialize'
        assert all(source in LIVE_SURFACE_SOURCES for source in sources)
        assert set(sources) == set(LIVE_SURFACE_SOURCES), 'the fixture must exercise every declared source'


#: ``(id, references.json bytes)`` — a footprint file that exists and cannot be
#: read as a footprint.
_UNREAD_FOOTPRINTS = (
    ('invalid-json', b'{not json'),
    ('undecodable', b'\xff'),
    ('json-array', b'[]'),
    ('affected-files-string', b'{"affected_files": "a/b.py"}'),
    ('affected-files-null', b'{"affected_files": null}'),
    ('no-path-entry', b'{"affected_files": [7, "  "]}'),
    ('entry-normalizes-to-empty', b'{"affected_files": ["./"]}'),
)
assert _UNREAD_FOOTPRINTS, '_UNREAD_FOOTPRINTS must not be empty'

#: ``(id, references.json bytes)`` — a plan with no footprint yet. ``None``
#: removes the file.
_NO_FOOTPRINT_YET = (
    ('no-references-file', None),
    ('affected-files-absent', b'{}'),
)
assert _NO_FOOTPRINT_YET, '_NO_FOOTPRINT_YET must not be empty'


def _seed_plan_launched_from_a_declarative_spec(plan_context) -> Path:
    """Seed two own specs and one live plan whose source spec is declarative.

    The source spec sits on a finished row, so it is not a gate candidate and
    the live plan is the only one. Returns the live plan's directory.
    """
    _seed_two_own_specs(plan_context)
    _seed_gate_sibling(plan_context, 'shipped', surface_lines=_surface(OUTSIDE_PATH))
    plan_dir = _write_live_plan(plan_context, LIVE_PLAN_ID, source_id=_SOURCE_SPEC_POINTER, affected_files=[])
    result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)
    assert _live_surfaces(result)[LIVE_PLAN_ID]['surface_source'] == LIVE_SURFACE_SOURCE_SPEC, (
        'the fixture plan must be comparable through its source spec before its footprint file is replaced'
    )
    assert [row['comparison_determinate'] for row in result['spec_comparisons']] == [True, True]
    return plan_dir


def _replace_footprint_file(plan_dir: Path, content: bytes | None) -> None:
    path = plan_dir / 'references.json'
    if content is None:
        path.unlink()
    else:
        path.write_bytes(content)


class TestUnreadLiveFootprint:
    """A footprint that could not be read is not a footprint that does not exist yet."""

    @pytest.mark.parametrize(
        'content',
        [case[1] for case in _UNREAD_FOOTPRINTS],
        ids=[case[0] for case in _UNREAD_FOOTPRINTS],
    )
    def test_an_unread_footprint_is_indeterminate_and_the_source_spec_is_not_consulted(self, plan_context, content):
        plan_dir = _seed_plan_launched_from_a_declarative_spec(plan_context)
        _replace_footprint_file(plan_dir, content)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _live_surfaces(result)[LIVE_PLAN_ID] == {
            'plan': LIVE_PLAN_ID,
            'comparable': False,
            'surface_source': LIVE_SURFACE_NONE,
        }
        assert result['live_indeterminate_plans'] == [LIVE_PLAN_ID]
        rows = result['spec_comparisons']
        assert len(rows) == 2, 'the own corpus did not materialize'
        for row in rows:
            assert row['comparison_determinate'] is False
            assert _blocking(row) == [_entry(CANDIDATE_KIND_LIVE_PLAN, LIVE_PLAN_ID, CANDIDATE_INDETERMINATE)]

    @pytest.mark.parametrize(
        'content',
        [case[1] for case in _NO_FOOTPRINT_YET],
        ids=[case[0] for case in _NO_FOOTPRINT_YET],
    )
    def test_a_plan_with_no_footprint_yet_is_compared_on_its_source_spec(self, plan_context, content):
        plan_dir = _seed_plan_launched_from_a_declarative_spec(plan_context)
        _replace_footprint_file(plan_dir, content)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _live_surfaces(result)[LIVE_PLAN_ID] == {
            'plan': LIVE_PLAN_ID,
            'comparable': True,
            'surface_source': LIVE_SURFACE_SOURCE_SPEC,
        }
        assert result['live_indeterminate_plans'] == []
        assert [row['comparison_determinate'] for row in result['spec_comparisons']] == [True, True]


class TestCorpusSurfacesRefusals:
    def test_an_unsafe_slug_is_refused(self):
        result = cmd_corpus_surfaces(_variant(_SURFACES_ARGS, slug='../escape'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_slug'

    def test_an_epic_with_no_store_tree_is_refused(self, plan_context):
        result = cmd_corpus_surfaces(_variant(_SURFACES_ARGS, slug='no-such-epic'))

        assert result['status'] == 'error'
        assert result['error'] == 'not_found'


class TestCorpusSurfacesReadOnlyBoundary:
    def test_surfaces_leaves_the_tree_byte_identical(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        root = _epic_dir(plan_context)
        before = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert before, 'fixture tree did not materialize'

        result = cmd_corpus_surfaces(_SURFACES_ARGS)

        after = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert after == before
        assert result['admitting_count'] == 1, (
            'the read-only claim must be proven on a scan that actually RESOLVED '
            'a surface — a scan finding nothing would leave the tree untouched vacuously'
        )


# =============================================================================
# Read-only boundary
# =============================================================================


class TestCorpusReadOnlyBoundary:
    def test_enumerate_and_verdicts_leave_the_tree_byte_identical(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='running')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _ADMISSION_CLAIMS)
        _write_spec(plan_context, 'PLAN-02-beta.md', _ONE_CLAIM)
        root = _epic_dir(plan_context)
        before = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert before, 'fixture tree did not materialize'

        cmd_corpus_enumerate(_ENUMERATE_ARGS)
        cmd_corpus_verdicts(_VERDICTS_ARGS)

        after = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert after == before


# =============================================================================
# Fenced-code-block state — suppression of the heading and bullet scans
# =============================================================================
#
# Every line-wise markdown scan in the module runs against a fence mask, because
# a ``#`` comment inside a fenced example is not a heading and a ``- item``
# inside one is not a bullet. Without the mask a fenced comment TERMINATES the
# enclosing section: the Expected Surface body is truncated at that line and
# every later path is dropped, so ``corpus cross-check`` reports a confident
# no-overlap while still counting the spec in ``specs_scanned`` — a silently
# narrowed population behind a clean zero. In ``_parse_claims`` the same
# truncation makes every later claim vanish, shifting ``--claim-index``
# addressing and understating ``claims_total``.
#
# Every detector carries a MATCHED PAIR. The positive controls prove a REAL
# heading still terminates the scan (the suppression is fence-scoped, not a
# blanket disable); the negative controls prove the fenced look-alike does not.

#: An Expected Surface whose fenced example's FIRST body line is a ``#`` comment —
#: the exact shape that truncated the section — followed by the DECLARED bullets.
#: ``OTHER_PATH`` is deliberately LAST, so an assertion that finds it proves the
#: whole declaration survived.
#:
#: The declared entries sit AFTER the fence rather than inside it, because the
#: single reader treats fenced content as a SAMPLE and never as a claim (its own
#: ``test_fenced_block_entries_are_ignored`` pins that). The defect this fixture
#: exists for is unaffected and is if anything pinned harder: if the fence is not
#: masked, the ``#`` comment reads as a heading, the section is truncated there,
#: and BOTH declared bullets vanish from the resolved set.
_FENCED_SURFACE = [
    '```text',
    '# the files this spec expects to touch',
    '```',
    *_surface(SHARED_PATH, OTHER_PATH),
]

#: The same Expected Surface written with a FOUR-backtick outer fence that
#: CONTAINS a three-backtick example — the ordinary way a spec shows a fenced
#: snippet inside a fenced block. CommonMark closes only on a run at least as
#: long as the opener, so the inner ``` lines are body text and the outer block
#: runs to the ```` line. A mask that compares only the delimiter CHARACTER ends
#: the block at the first inner ```, after which the ``#`` comment on the next
#: line reads as a heading and truncates the section — so BOTH declared bullets
#: vanish and the spec resolves as ``prose``, a confident empty surface over a
#: spec that declared two files. This case is the reason the relocated reader
#: retains the opening run's LENGTH and not merely its character.
#: The nested fenced BLOCK on its own, without the declaration that follows it.
#:
#: The mask cases take the block by itself, because they are about where a block
#: BEGINS and ENDS; the surface cases take the block PLUS the declared bullets,
#: because the single reader resolves entries only OUTSIDE a fence. Sharing one
#: fixture between the two would make each case's expected mask length a fact
#: about the other case's fixture.
_NESTED_FENCE_BLOCK = [
    '````text',
    '# the files this spec expects to touch',
    '```',
    '# an inner example, not the close of the outer block',
    '```',
    '````',
]

_NESTED_FENCED_SURFACE = [
    *_NESTED_FENCE_BLOCK,
    *_surface(SHARED_PATH, OTHER_PATH),
]

#: Two real claims with a fenced example between them. The fence carries both a
#: ``#`` comment (a heading look-alike) and a ``- `` line (a bullet look-alike),
#: so one fixture exercises both suppressions.
_FENCED_CLAIMS = [
    _DEFAULT_CLAIM,
    '',
    '```text',
    '# an illustrative fragment, not a heading',
    '- an illustrative bullet, not a claim',
    '```',
    '',
    '- OBSERVED: a second claim — read at `b.py` § `g`',
]


class TestFenceMask:
    """The mask itself, asserted against a published per-line population."""

    def test_should_mark_only_the_fenced_run(self):
        lines = ['before', '```text', '# not a heading', '```', '# a real heading']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines), 'the mask must carry one entry per scanned line'
        assert mask == [False, True, True, True, False]

    def test_an_unterminated_fence_runs_to_the_end_of_the_document(self):
        # CommonMark's rule, and the conservative reading: text that may be code
        # is treated as code rather than admitted as a heading.
        lines = ['```text', '# not a heading', 'still inside the block']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert mask == [True, True, True]

    def test_a_tilde_line_does_not_close_a_backtick_fence(self):
        # A close must be built from the character that OPENED the block.
        lines = ['```text', '~~~', '# still fenced', '```', '# a real heading']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert mask == [True, True, True, True, False]

    def test_a_four_backtick_block_masks_a_three_backtick_example(self):
        # The straddling case: the run LENGTH decides the close, not just the
        # character. Reading the character alone ends the outer block at the
        # first inner ```, leaving the real fenced body — and the paths after
        # it — unmasked behind a mask that still reports one entry per line.
        lines = ['before', *_NESTED_FENCE_BLOCK, '# a real heading']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines), 'the mask must carry one entry per scanned line'
        assert sum(mask) == len(_NESTED_FENCE_BLOCK), (
            f'{sum(mask)} of {len(lines)} lines masked, expected exactly the '
            f'{len(_NESTED_FENCE_BLOCK)}-line fenced block'
        )
        assert mask == [False, *[True] * len(_NESTED_FENCE_BLOCK), False]

    def test_a_shorter_run_does_not_close_a_longer_opener(self):
        # No delimiter here is long enough to close, so the block runs to the
        # end of the document — the unterminated-fence reading, reached through
        # the run-length comparison rather than through an absent delimiter.
        lines = ['````text', '```', '# still fenced', '```', 'also still fenced']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert sum(mask) == len(lines), (
            f'{sum(mask)} of {len(lines)} lines masked, expected every line: a '
            'three-backtick run cannot close a four-backtick opener'
        )

    def test_an_equal_length_run_closes_the_block(self):
        # Control against a fix that passes by never closing a long fence.
        lines = ['````text', '# not a heading', '````', '# a real heading']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert mask == [True, True, True, False]

    def test_a_longer_run_closes_a_shorter_opener(self):
        # CommonMark closes on AT LEAST the opening length, not on equality.
        lines = ['```text', '# not a heading', '`````', '# a real heading']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert mask == [True, True, True, False]

    def test_a_delimiter_carrying_an_info_string_does_not_close_a_block(self):
        # Only the OPENING fence may carry an info string, so a ```python line
        # inside a block is body text — the same conservative direction.
        lines = ['```text', '```python', '# still fenced', '```', '# a real heading']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert mask == [True, True, True, True, False]

    def test_an_unfenced_document_masks_nothing(self):
        # Negative control on the mask itself: a REAL document with real
        # headings, not an empty one, must produce an all-False mask.
        lines = ['## Expected Surface', '', SHARED_PATH, '', '## Objective']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert not any(mask)


class TestFencedSectionSpan:
    """``orchestrator._section_span`` against its own fence mask.

    Exercised through ``CLAIM_LABELS_HEADING_RE`` — the heading this module still
    owns — now that the ``## Expected Surface`` grammar has moved to the single
    reader in ``script-shared``. The primitive under test is unchanged; only the
    heading it is driven with is, and the two are interchangeable here because
    both are ordinary addressed ATX headings fed to the same scanner.
    """

    def test_a_real_heading_still_ends_a_section(self):
        # Positive control: the terminator works, so the negative control below
        # is testing suppression rather than a scan that never terminates.
        lines = ['## Claim Labels', '', SHARED_PATH, '', '## Objective', '', OTHER_PATH]

        start, end = section_span(lines, CLAIM_LABELS_HEADING_RE)

        body = '\n'.join(lines[start:end])
        assert (start, end) == (1, 4)
        assert SHARED_PATH in body
        assert OTHER_PATH not in body

    def test_a_hash_line_inside_a_fence_does_not_end_a_section(self):
        lines = ['## Claim Labels', '', *_FENCED_SURFACE, '', '## Objective']

        start, end = section_span(lines, CLAIM_LABELS_HEADING_RE)

        body = '\n'.join(lines[start:end])
        assert '# the files this spec expects to touch' in body
        assert OTHER_PATH in body, 'a fenced comment truncated the section body'

    def test_a_fenced_heading_does_not_open_a_section(self):
        # The opening scan carries the same state: a fenced ``## Claim Labels``
        # line inside an earlier example is not this document's section.
        lines = ['```text', '## Claim Labels', OTHER_PATH, '```']

        assert section_span(lines, CLAIM_LABELS_HEADING_RE) == (-1, -1)


class TestFencedExpectedSurface:
    def test_a_fenced_path_list_with_a_leading_comment_yields_every_path(self, tmp_path):
        declared = (SHARED_PATH, OTHER_PATH)
        text = _spec_text([_DEFAULT_CLAIM], list(_FENCED_SURFACE))

        paths = expected_surface_paths(text, tmp_path)

        assert len(paths) == len(declared), (
            f'{len(declared)} path(s) declared after the fenced example, {len(paths)} extracted'
        )
        assert paths == set(declared)

    def test_a_nested_fenced_path_list_yields_every_path(self, tmp_path):
        # The consumer-level proof that the run-length comparison reaches the
        # defect it was filed for: with the outer block ended at the first inner
        # ```, the following ``#`` comment reads as a heading and truncates the
        # section, dropping every path declared after it.
        declared = (SHARED_PATH, OTHER_PATH)
        text = _spec_text([_DEFAULT_CLAIM], list(_NESTED_FENCED_SURFACE))

        paths = expected_surface_paths(text, tmp_path)

        assert len(paths) == len(declared), (
            f'{len(declared)} path(s) declared after the nested fenced example, {len(paths)} extracted'
        )
        assert paths == set(declared)

    def test_cross_check_reports_an_overlap_declared_after_a_nested_fence(self, plan_context):
        # End to end through the verb: the overlapping path sits after the inner
        # three-backtick example, so a truncated section reports a confident
        # no-overlap while still counting the spec in ``specs_scanned``.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=list(_NESTED_FENCED_SURFACE))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['specs_scanned'] == 1, 'the own corpus did not materialize'
        assert result['candidates_scanned'] == 1, 'the candidate population did not materialize'
        assert result['file_overlap_match_count'] == 1
        assert result['file_overlap_matches'][0]['overlapping_files'] == OTHER_PATH
        assert result['collision_detected'] is True

    def test_a_path_outside_the_section_is_still_excluded(self, tmp_path):
        # Negative control: the fix widens the body past a fenced comment, it
        # does not stop bounding the section.
        text = _spec_text(
            [_DEFAULT_CLAIM],
            list(_FENCED_SURFACE),
            objective=f'Background reading: {OUTSIDE_PATH} explains the seam.',
        )

        paths = expected_surface_paths(text, tmp_path)

        assert OUTSIDE_PATH not in paths
        assert paths == {SHARED_PATH, OTHER_PATH}

    def test_cross_check_reports_the_overlap_a_fenced_comment_used_to_hide(self, plan_context):
        # The end-to-end consequence: the overlap is on the LAST path of the
        # fenced list, the one a truncated body drops.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=list(_FENCED_SURFACE))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['specs_scanned'] == 1, 'the own corpus did not materialize'
        assert result['candidates_scanned'] == 1, 'the candidate population did not materialize'
        assert result['file_overlap_match_count'] == 1
        assert result['file_overlap_matches'][0]['overlapping_files'] == OTHER_PATH
        assert result['collision_detected'] is True


class TestFencedClaimParsing:
    def test_a_real_heading_still_ends_the_claim_section(self, plan_context):
        # Positive control: ``_DEFAULT_SURFACE`` is itself a top-level bullet, so
        # a claim count of 1 proves the ``## Expected Surface`` heading terminated
        # the claim section rather than the scan simply finding one bullet.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['specs_scanned'] == 1
        assert result['claims_scanned'] == 1

    def test_a_fenced_bullet_is_not_counted_and_later_claims_survive(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _FENCED_CLAIMS)

        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['specs_scanned'] == 1
        assert result['claims_scanned'] == 2, (
            'the fenced bullet was counted as a claim, or the fenced comment '
            'truncated the section and dropped the claim after it'
        )

    def test_claim_index_addressing_survives_a_fenced_block(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _FENCED_CLAIMS)

        stamped = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 1, evidence='second only'))
        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert stamped['status'] == 'success'
        assert stamped['claims_total'] == 2
        assert result['count'] == 1
        assert result['claims'][0]['claim_index'] == 1
        assert result['claims'][0]['evidence'] == 'second only'

    def test_a_verdict_stamped_before_a_fence_round_trips(self, plan_context):
        # Exercises ``_claim_block_end`` with fence state: the insertion point for
        # a claim whose block CONTAINS a fenced example.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _FENCED_CLAIMS)

        cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0, evidence='first only'))
        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['claims_scanned'] == 2, 'the stamp changed the claim population'
        assert result['count'] == 1
        assert result['claims'][0]['claim_index'] == 0
        assert result['claims'][0]['evidence'] == 'first only'


# =============================================================================
# Indentation boundary — the 0-3 space bound on fences and ATX headings
# =============================================================================
#
# CommonMark bounds block-level leading indentation to three spaces and counts a
# tab as four columns, so a four-space- or tab-indented delimiter inside a block
# is body text rather than a close, and one at top level opens nothing. Every
# control below is parametrized over a PUBLISHED indent population and pinned on
# BOTH sides of the boundary, because each earlier round's controls sat entirely
# on the permitted side of the clause it had just moved — a shape that passes
# while the scanner still disagrees with the rendered document.

#: The leading indentation CommonMark PERMITS on a fence delimiter or an ATX
#: heading. Enumerated rather than sampled: the boundary is at four columns, so
#: every value below it is a distinct case the scanner must admit.
_PERMITTED_INDENTS = ('', ' ', '  ', '   ')

#: The leading indentation CommonMark REJECTS. Four spaces is the first rejected
#: width; the tab-bearing forms are rejected because a tab advances to the next
#: four-column tab stop, so each of them reaches column four or beyond. All four
#: tab forms are kept because a bound written over ``\s`` admits every one of
#: them while a bound written over the literal space admits none.
_REJECTED_INDENTS = ('    ', '     ', '\t', ' \t', '   \t')

#: An Expected Surface fenced path list carrying a FOUR-SPACE-INDENTED
#: triple-backtick delimiter. That line is body text, so the outer block runs to
#: the column-0 close. Reading it as a close ends the block early, after which
#: the column-0 ``#`` comment on the next line reads as a heading and truncates
#: the section — and because BOTH declared paths sit after the indented
#: delimiter, the extracted surface is EMPTIED rather than merely shortened,
#: which is a confident no-overlap over a spec that declared two files.
#: The over-indented-delimiter BLOCK on its own — the mask-level counterpart of
#: :data:`_INDENTED_DELIMITER_SURFACE`, kept separate for the same reason
#: :data:`_NESTED_FENCE_BLOCK` is.
_INDENTED_DELIMITER_BLOCK = [
    '```text',
    '# the files this spec expects to touch',
    '    ```',
    '# an indented delimiter is body text, not the close of this block',
    '```',
]

_INDENTED_DELIMITER_SURFACE = [
    *_INDENTED_DELIMITER_BLOCK,
    *_surface(SHARED_PATH, OTHER_PATH),
]

#: The same shape with a TAB-indented delimiter. Kept as its own fixture rather
#: than folded into the parametrization above because the consumer-level proof
#: has to run end to end through the relocated single reader, and a tab reaches
#: the four-column boundary by a different mechanism than four spaces do.
_TAB_DELIMITER_SURFACE = [
    '```text',
    '# the files this spec expects to touch',
    '\t```',
    '# a tab is four columns, so this is body text too',
    '```',
    *_surface(SHARED_PATH, OTHER_PATH),
]

#: Two real claims with a fenced example between them whose body carries a
#: FOUR-SPACE-INDENTED triple-backtick line followed by a ``- `` line that is
#: still inside the block. Reading the indented delimiter as a close makes that
#: in-fence bullet the claim at index 1 — the index ``corpus set-verdict`` uses
#: to pick the bullet it WRITES — so the stamp lands inside the fenced example
#: instead of under the second real claim. Note that the pre-fix parse reports
#: the SAME claim count of two, because the column-0 ``` line then opens a fresh
#: block that swallows the real second claim: the count is not the
#: discriminator here, the membership is.
_INDENTED_DELIMITER_CLAIMS = [
    '- OBSERVED: first claim — read at `a.py` § `f`',
    '',
    '```text',
    '# an illustrative fragment, not a heading',
    '    ```',
    '- an illustrative bullet, not a claim',
    '```',
    '',
    '- OBSERVED: second claim — read at `b.py` § `g`',
]


class TestIndentPopulations:
    def test_the_swept_indent_populations_are_published_and_disjoint(self):
        """Publishes the population every parametrized control below sweeps."""
        assert len(_PERMITTED_INDENTS) == 4, (
            f'{len(_PERMITTED_INDENTS)} permitted indent(s) swept, expected the '
            'four widths below the four-column boundary'
        )
        assert len(_REJECTED_INDENTS) == 5, (
            f'{len(_REJECTED_INDENTS)} rejected indent(s) swept, expected two '
            'space widths at or past the boundary plus three tab-bearing forms'
        )
        assert not set(_PERMITTED_INDENTS) & set(_REJECTED_INDENTS)
        assert sum('\t' in indent for indent in _REJECTED_INDENTS) == 3, 'the tab arm of the rejected population shrank'


class TestFenceDelimiterIndentationBound:
    """The bound applies independently to the OPEN and the CLOSE decision."""

    @pytest.mark.parametrize('indent', _PERMITTED_INDENTS)
    def test_a_permitted_indent_both_opens_and_closes_a_block(self, indent):
        # Positive control: the bound must not disable the indentation
        # CommonMark allows. Opener and closer carry the same indent here; the
        # independence of the two is pinned separately below.
        lines = [f'{indent}```text', '# not a heading', f'{indent}```', '# a real heading']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines), 'the mask must carry one entry per scanned line'
        assert mask == [True, True, True, False]

    def test_the_opening_and_closing_indents_need_not_match(self):
        # CommonMark bounds each delimiter independently rather than requiring
        # the close to reproduce the opener's indentation.
        lines = ['   ```text', '# not a heading', ' ```', '# a real heading']

        mask = fenced_mask(lines)

        assert mask == [True, True, True, False]

    @pytest.mark.parametrize('indent', _REJECTED_INDENTS)
    def test_a_rejected_indent_does_not_close_an_open_block(self, indent):
        # The finding's direction: a delimiter past the bound is body text, so
        # the block runs on and the heading look-alike after it stays masked.
        lines = [
            '```text',
            '# not a heading',
            f'{indent}```',
            '# still not a heading',
            '```',
            '# a real heading',
        ]

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert mask == [True, True, True, True, True, False]

    @pytest.mark.parametrize('indent', _REJECTED_INDENTS)
    def test_a_rejected_indent_does_not_open_a_block(self, indent):
        # The OTHER direction across the same boundary, and the reason the
        # docstring no longer claims a uniform bias: an over-indented delimiter
        # opens nothing, so the real heading after it must still be seen.
        lines = [f'{indent}```text', '# a real heading', 'trailing prose']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert not any(mask)

    def test_a_backtick_fence_whose_info_string_carries_a_backtick_opens_nothing(self):
        # A backtick fence's info string may not itself contain a backtick, so
        # this is a paragraph — the shape a sentence takes when it opens with
        # the fence marker and then quotes inline code. Reading it as an opener
        # masks the remainder of the document behind one prose line.
        lines = ['``` see `x` for the marker', '# a real heading', 'trailing prose']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert not any(mask)

    def test_a_tilde_fence_may_carry_a_backtick_in_its_info_string(self):
        # Matched pair: the info-string restriction is backtick-fence-scoped,
        # not a blanket ban on backticks in an info string.
        lines = ['~~~ see `x` for the marker', '# not a heading', '~~~', '# a real heading']

        mask = fenced_mask(lines)

        assert len(mask) == len(lines)
        assert mask == [True, True, True, False]


class TestHeadingIndentationBound:
    """The same clause, opposite direction: 1-3 space ATX headings ARE headings."""

    @pytest.mark.parametrize('indent', _PERMITTED_INDENTS)
    def test_a_permitted_indent_still_opens_a_section(self, indent):
        lines = [
            f'{indent}## Claim Labels',
            '',
            SHARED_PATH,
            '',
            '## Objective',
            '',
            OTHER_PATH,
        ]

        start, end = section_span(lines, CLAIM_LABELS_HEADING_RE)

        body = '\n'.join(lines[start:end])
        assert (start, end) == (1, 4)
        assert SHARED_PATH in body
        assert OTHER_PATH not in body

    @pytest.mark.parametrize('indent', _PERMITTED_INDENTS)
    def test_a_permitted_indent_still_terminates_a_section(self, indent):
        lines = ['## Claim Labels', '', SHARED_PATH, f'{indent}## Objective', '', OUTSIDE_PATH]

        start, end = section_span(lines, CLAIM_LABELS_HEADING_RE)

        body = '\n'.join(lines[start:end])
        assert (start, end) == (1, 3)
        assert SHARED_PATH in body
        assert OUTSIDE_PATH not in body

    @pytest.mark.parametrize('indent', _REJECTED_INDENTS)
    def test_a_rejected_indent_is_not_a_heading(self, indent):
        lines = [f'{indent}## Claim Labels', SHARED_PATH]

        assert HEADING_RE.match(lines[0]) is None
        assert CLAIM_LABELS_HEADING_RE.match(lines[0]) is None
        assert section_span(lines, CLAIM_LABELS_HEADING_RE) == (-1, -1)


class TestAtxHeadingShape:
    """The rest of the ATX clause the section scanners depend on."""

    def test_a_hashtag_word_is_not_a_heading(self):
        assert HEADING_RE.match('#hashtag') is None

    def test_a_seven_hash_run_is_not_a_heading(self):
        assert HEADING_RE.match('####### too many hashes') is None

    def test_a_bare_hash_line_is_a_heading(self):
        # An empty ATX heading is still a heading, so it still terminates the
        # section above it rather than reading as body text.
        assert HEADING_RE.match('##') is not None

    def test_a_tab_separated_heading_is_recognised(self):
        assert CLAIM_LABELS_HEADING_RE.match('##\tClaim Labels') is not None

    def test_an_optional_closing_hash_sequence_is_accepted(self):
        assert CLAIM_LABELS_HEADING_RE.match('## Claim Labels ##') is not None
        assert CLAIM_LABELS_HEADING_RE.match('  ## Claim Labels ###') is not None

    def test_a_trailing_hash_run_without_a_separator_is_not_a_closing_sequence(self):
        # The closing sequence must be preceded by whitespace, so this is a
        # heading whose TEXT differs and therefore not the addressed section.
        assert CLAIM_LABELS_HEADING_RE.match('## Claim Labels##') is None


#: The heading-case variants a spec may legitimately use. Markdown does not make
#: a heading's case significant, so each of these names the SAME section as the
#: template casing — they are spellings, not different sections.
_SURFACE_HEADING_CASES = ('## Expected Surface', '## expected surface', '## EXPECTED SURFACE')
_CLAIM_HEADING_CASES = ('## Claim Labels', '## claim labels', '## CLAIM LABELS')


def _spec_with_headings(
    claim_heading: str,
    surface_heading: str,
    claim_lines: list,
    surface_lines: list,
) -> str:
    """Render a spec whose two addressed headings are written verbatim.

    ``_spec_text`` hard-codes the template casing, which is exactly the variable
    under test here, so the two headings are caller-supplied instead.
    """
    lines = [
        '# PLAN-NN: Fixture',
        '',
        '## Objective',
        '',
        'Fixture objective.',
        '',
        claim_heading,
        '',
        *claim_lines,
        '',
        surface_heading,
        '',
        *surface_lines,
    ]
    return '\n'.join(lines) + '\n'


class TestHeadingCaseIsNotSectionIdentity:
    """A case-variant heading names the SAME section as its template-cased twin.

    The scanners matched the two addressed headings case-SENSITIVELY, so a spec
    written ``## expected surface`` resolved to an empty surface and an empty
    claim list. That is the confident-absence shape: nothing errors, the spec is
    still counted in ``specs_scanned``, and a zero overlap reads as "no
    collision" when the truth is "never looked". Each control below asserts the
    OBSERVED EVIDENCE — the resolved path set, the parsed claim list, and the
    population size — because a bare pass/fail cannot tell those two apart.
    """

    # --- Expected Surface: positive control ---------------------------------

    @pytest.mark.parametrize('surface_heading', _SURFACE_HEADING_CASES)
    def test_a_case_variant_surface_heading_yields_the_same_declared_paths(self, surface_heading, tmp_path):
        declared = (SHARED_PATH, OTHER_PATH)
        template = _spec_with_headings('## Claim Labels', '## Expected Surface', [_DEFAULT_CLAIM], _surface(*declared))
        variant = _spec_with_headings('## Claim Labels', surface_heading, [_DEFAULT_CLAIM], _surface(*declared))

        template_paths = expected_surface_paths(template, tmp_path / 'template')
        variant_paths = expected_surface_paths(variant, tmp_path / 'variant')

        # The population the assertion was computed over, stated beside it: a
        # two-path surface, so an empty result is a measured miss, not an
        # uninteresting "there was nothing to find".
        assert len(template_paths) == len(declared), (
            f'{len(declared)} path(s) declared, {len(template_paths)} extracted '
            'from the TEMPLATE-cased spec — the comparand itself is broken'
        )
        assert variant_paths == set(declared), (
            f'{len(declared)} path(s) declared under {surface_heading!r}, {len(variant_paths)} extracted'
        )
        assert variant_paths == template_paths

    # --- Expected Surface: negative control ----------------------------------

    def test_a_spec_that_declares_no_surface_section_still_resolves_to_empty(self, tmp_path):
        # Matched negative control. Case-blindness must not manufacture a
        # section: a spec with genuinely no Expected Surface heading resolves to
        # the empty set, and that zero is the CORRECT answer here.
        lines = [
            '# PLAN-NN: Fixture',
            '',
            '## Objective',
            '',
            f'Background reading: {OUTSIDE_PATH} explains the seam.',
            '',
            '## Claim Labels',
            '',
            _DEFAULT_CLAIM,
        ]
        text = '\n'.join(lines) + '\n'

        paths = expected_surface_paths(text, tmp_path)

        assert paths == set()
        # The path IS present in the document — so the empty result is the
        # section boundary holding, not the extractor failing to see anything.
        assert OUTSIDE_PATH in text

    def test_a_near_miss_heading_that_is_not_a_case_variant_is_still_rejected(self, tmp_path):
        # Case-blindness is not word-blindness: a DIFFERENT heading text must
        # still fail to open the section, or the widening went too far.
        text = _spec_with_headings(
            '## Claim Labels',
            '## Expected Surfaces',
            [_DEFAULT_CLAIM],
            _surface(SHARED_PATH, OTHER_PATH),
        )

        assert expected_surface_paths(text, tmp_path) == set()

    # --- Claim Labels: the symmetric peer pair -------------------------------

    @pytest.mark.parametrize('claim_heading', _CLAIM_HEADING_CASES)
    def test_a_case_variant_claim_heading_yields_the_same_parsed_claims(self, claim_heading):
        claim_lines = [
            '- OBSERVED: first claim — read at `a.py` § `f`',
            '- OBSERVED: second claim — read at `b.py` § `g`',
        ]
        variant = _spec_with_headings(claim_heading, '## Expected Surface', claim_lines, list(_DEFAULT_SURFACE))

        section = parse_claim_section(variant.splitlines())
        claims = section['claims']

        assert section['state'] == CLAIM_SECTION_PARSED
        assert len(claims) == len(claim_lines), (
            f'{len(claim_lines)} claim(s) declared under {claim_heading!r}, {len(claims)} parsed'
        )
        assert [claim['text'] for claim in claims] == [
            'OBSERVED: first claim — read at `a.py` § `f`',
            'OBSERVED: second claim — read at `b.py` § `g`',
        ]

    def test_a_spec_that_declares_no_claim_section_still_parses_no_claims(self):
        # Matched negative control for the claim peer. The empty claim list is
        # asserted TOGETHER with the state that explains it: after the parse-state
        # split, "no claims" is only the right answer here because the section is
        # genuinely ABSENT rather than merely unread.
        lines = [
            '# PLAN-NN: Fixture',
            '',
            '## Objective',
            '',
            'Fixture objective.',
            '',
            '## Expected Surface',
            '',
            *_DEFAULT_SURFACE,
        ]

        section = parse_claim_section(lines)

        assert section['claims'] == []
        assert section['state'] == CLAIM_SECTION_ABSENT

    def test_the_section_span_locates_a_case_variant_heading(self):
        # The shared primitive both consumers ride, pinned directly: the span is
        # resolved rather than the (-1, -1) "absent" pair. Driven through the
        # SURVIVING peer heading, which exercises the identical primitive against
        # a section ``orchestrator.py`` still owns; the surface heading's own
        # case-insensitivity is now pinned in the single reader's suite.
        lines = ['## claim labels', '', SHARED_PATH, '', '## Objective']

        assert section_span(lines, CLAIM_LABELS_HEADING_RE) != (-1, -1)


class TestIndentedDelimiterExpectedSurface:
    """Consumer-level proof: the declared path set survives the indented line."""

    @pytest.mark.parametrize(
        ('label', 'surface'),
        (('four-space', _INDENTED_DELIMITER_SURFACE), ('tab', _TAB_DELIMITER_SURFACE)),
    )
    def test_a_fenced_list_containing_an_over_indented_delimiter_yields_every_path(self, label, surface, tmp_path):
        declared = (SHARED_PATH, OTHER_PATH)
        text = _spec_text([_DEFAULT_CLAIM], list(surface))

        paths = expected_surface_paths(text, tmp_path)

        assert len(paths) == len(declared), (
            f'{len(declared)} path(s) declared after the {label}-indented delimiter, {len(paths)} extracted'
        )
        assert paths == set(declared)

    def test_a_path_outside_the_section_is_still_excluded(self, tmp_path):
        # Negative control: widening the body past an over-indented delimiter
        # must not stop the section being bounded at all.
        text = _spec_text(
            [_DEFAULT_CLAIM],
            list(_INDENTED_DELIMITER_SURFACE),
            objective=f'Background reading: {OUTSIDE_PATH} explains the seam.',
        )

        paths = expected_surface_paths(text, tmp_path)

        assert OUTSIDE_PATH not in paths
        assert paths == {SHARED_PATH, OTHER_PATH}

    def test_cross_check_reports_the_overlap_an_indented_delimiter_used_to_hide(self, plan_context):
        # End to end through the verb: with the section emptied, the spec is
        # still counted in ``specs_scanned`` and the zero reads as clean.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=list(_INDENTED_DELIMITER_SURFACE))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OTHER_PATH])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['specs_scanned'] == 1, 'the own corpus did not materialize'
        assert result['candidates_scanned'] == 1, 'the candidate population did not materialize'
        assert result['file_overlap_match_count'] == 1
        assert result['file_overlap_matches'][0]['overlapping_files'] == OTHER_PATH
        assert result['collision_detected'] is True


class TestIndentedDelimiterClaimAddressing:
    """Write-path proof: ``--claim-index`` still addresses the intended bullet."""

    def test_the_parsed_claims_exclude_the_in_fence_bullet(self):
        lines = _spec_text(list(_INDENTED_DELIMITER_CLAIMS)).splitlines()

        section = parse_claim_section(lines)
        claims = section['claims']

        assert section['state'] == CLAIM_SECTION_PARSED
        assert len(claims) == 2, (
            f'{len(claims)} claim(s) parsed from a section declaring 2 — note the '
            'count alone does not discriminate here, so the membership is asserted next'
        )
        assert [claim['text'] for claim in claims] == [
            'OBSERVED: first claim — read at `a.py` § `f`',
            'OBSERVED: second claim — read at `b.py` § `g`',
        ]

    def test_claim_index_one_writes_under_the_second_claim_not_the_fenced_bullet(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        spec = _write_spec(plan_context, 'PLAN-01-alpha.md', list(_INDENTED_DELIMITER_CLAIMS))

        stamped = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 1, evidence='second only'))

        assert stamped['status'] == 'success'
        assert stamped['claims_total'] == 2, 'the claim population did not materialize'
        text = spec.read_text(encoding='utf-8')
        assert text.count('- verdict:') == 1, 'a claim must never carry two verdicts'
        assert text.index('- verdict:') > text.index('- an illustrative bullet'), (
            'the verdict was written inside the fenced example — --claim-index 1 addressed the in-fence bullet'
        )
        assert text.index('- verdict:') > text.index('- OBSERVED: second claim'), (
            'the verdict was written above the second claim rather than beneath it'
        )

    def test_the_stamped_verdict_reads_back_bound_to_the_second_claim(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', list(_INDENTED_DELIMITER_CLAIMS))

        cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 1, evidence='second only'))
        result = cmd_corpus_verdicts(_VERDICTS_ARGS)

        assert result['specs_scanned'] == 1
        assert result['claims_scanned'] == 2, 'the stamp changed the claim population'
        assert result['count'] == 1
        assert result['claims'][0]['claim_index'] == 1
        assert result['claims'][0]['evidence'] == 'second only'

    def test_an_index_past_the_real_claims_is_rejected_without_writing(self, plan_context):
        # Negative control on the same addressing: the in-fence bullet is not
        # reachable by index at all, so index 2 is out of range over a
        # population of 2.
        _write_status(plan_context, [_row('PLAN-01')])
        spec = _write_spec(plan_context, 'PLAN-01-alpha.md', list(_INDENTED_DELIMITER_CLAIMS))
        before = spec.read_bytes()

        result = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 2))

        assert result['status'] == 'error'
        assert result['error'] == 'claim_index_out_of_range'
        assert result['claims_total'] == 2
        assert result['claim_section_state'] == CLAIM_SECTION_PARSED
        assert '--section-scope' in result['recovery']
        assert spec.read_bytes() == before


# =============================================================================
# Non-vacuity guard for the indentation bound (pre-fix negative fixtures)
# =============================================================================
#
# The controls above are green by construction once the bound is in place, which
# is exactly the shape that let the preceding two rounds pass while the scanner
# still disagreed with the rendered document. These fixtures carry the pre-fix
# scanners VERBATIM — this module's accepted substitute for a red-first run,
# matching the negative-fixture pattern in
# ``test_orchestrator_read_boundary_contract.py`` — so the bound is proven to
# have CHANGED the match set rather than merely to be present.

#: The pre-fix delimiter regex, verbatim: an unbounded leading-whitespace
#: anchor, which admits any indentation and any tab.
_PRE_FIX_FENCE_DELIMITER_RE = re.compile(r'^\s*(?P<fence>`{3,}|~{3,})(?P<info>.*)$')

#: The pre-fix generic ATX heading regex, verbatim: column-0 only.
_PRE_FIX_HEADING_RE = re.compile(r'^#{1,6}\s')


def _pre_fix_fenced_mask(lines: list[str]) -> list[bool]:
    """The pre-fix mask, reproduced verbatim as frozen evidence.

    Not a second implementation to keep in step with the live one: it exists
    only to show that the fix changed behaviour on the recorded input. It
    differs from the live mask in exactly the two clauses this round closed —
    the unbounded indent anchor it matches with, and the absent info-string
    clause on an OPENING backtick fence.
    """
    mask = [False] * len(lines)
    open_char = ''
    open_length = 0
    for index, line in enumerate(lines):
        match = _PRE_FIX_FENCE_DELIMITER_RE.match(line)
        if match is None:
            mask[index] = bool(open_char)
            continue
        mask[index] = True
        run = match.group('fence')
        if not open_char:
            open_char, open_length = run[0], len(run)
        elif run[0] == open_char and len(run) >= open_length and not match.group('info').strip():
            open_char, open_length = '', 0
    return mask


def test_the_bound_changed_the_delimiter_match_set():
    admitted_before = [indent for indent in _REJECTED_INDENTS if _PRE_FIX_FENCE_DELIMITER_RE.match(f'{indent}```')]
    admitted_now = [indent for indent in _REJECTED_INDENTS if _orch._FENCE_DELIMITER_RE.match(f'{indent}```')]

    assert len(admitted_before) == len(_REJECTED_INDENTS), (
        f'{len(admitted_before)} of {len(_REJECTED_INDENTS)} rejected indents were admitted '
        'by the pre-fix regex — the negative fixture no longer reproduces it, so every '
        'control above is vacuous'
    )
    assert admitted_now == [], (
        f'{len(admitted_now)} of {len(_REJECTED_INDENTS)} rejected indents are still admitted by the live regex'
    )


def test_the_bound_changed_the_heading_match_set():
    indented = [indent for indent in _PERMITTED_INDENTS if indent]
    rejected_before = [indent for indent in indented if _PRE_FIX_HEADING_RE.match(f'{indent}## Objective') is None]
    accepted_now = [indent for indent in _PERMITTED_INDENTS if HEADING_RE.match(f'{indent}## Objective')]

    assert len(rejected_before) == len(indented) == 3, (
        f'{len(rejected_before)} of {len(indented)} indented headings were rejected by the '
        'pre-fix regex — the negative fixture no longer reproduces it'
    )
    assert len(accepted_now) == len(_PERMITTED_INDENTS), (
        f'{len(accepted_now)} of {len(_PERMITTED_INDENTS)} permitted indents are accepted now'
    )


def test_the_pre_fix_mask_reproduces_the_recorded_disagreement():
    """The recorded finding, line for line, against the fixed mask beside it."""
    lines = list(_INDENTED_DELIMITER_BLOCK)

    pre_fix = _pre_fix_fenced_mask(lines)
    fixed = fenced_mask(lines)

    assert len(pre_fix) == len(fixed) == len(lines) == 5
    assert pre_fix == [True, True, True, False, True], 'the negative fixture no longer reproduces the pre-fix mask'
    assert fixed == [True] * len(lines)
    assert sum(pre_fix) == 4, (
        f'{sum(pre_fix)} of {len(lines)} lines masked before the fix, {sum(fixed)} after — '
        "the unmasked line is the block's ``#`` comment, and reading it as a heading is "
        'what truncated the enclosing section and emptied the surface declared after it'
    )


def test_the_pre_fix_regex_opened_a_fence_on_a_prose_line_quoting_inline_code():
    lines = ['``` see `x` for the marker', '# a real heading', 'trailing prose']

    pre_fix = _pre_fix_fenced_mask(lines)
    fixed = fenced_mask(lines)

    assert pre_fix == [True, True, True], (
        'the negative fixture no longer reproduces the pre-fix reading of an inadmissible backtick info string'
    )
    assert not any(fixed), (
        f'{sum(fixed)} of {len(lines)} lines masked — a backtick fence whose info string '
        'carries a backtick is a paragraph, not an opener'
    )


# =============================================================================
# Non-vacuity guard for the own-corpus tally and the comparable population
# =============================================================================
#
# The two controls in ``TestCrossCheckPublishesTheComparedPopulation`` are green
# by construction once both fixes are in place — the same shape that let the
# pre-existing tally invariant pass over a fixture with no sibling epic, which is
# how the contamination survived review.
#
# Each control below reproduces a pre-fix expression verbatim and asserts it
# disagrees with the SHIPPED PRODUCTION VALUE over the same inputs. Binding the
# comparison to the real code rather than to a re-typed copy of it is the point:
# a control whose "shipped" side is re-implemented locally proves only that two
# expressions differ, and would stay green if the fix were reverted — which is
# exactly the confident-but-inert signal this epic exists to remove. The
# production side here comes from ``cmd_corpus_cross_check`` and ``_spec_record``
# themselves, so reverting either fix turns these red.


def _pre_fix_own_unreadable_count(shared_unreadable: list) -> int:
    """The pre-fix own-unreadable tally, verbatim: the length of the SHARED list.

    The shipped expression derives the count from the OWN population instead
    (``len(own_paths) - len(own)``), which is why this reproduction takes only the
    shared list — taking the own population would make it the shipped rule.
    """
    return len(shared_unreadable)


def _own_unreadable_tally(result: dict) -> int:
    """The shipped own-unreadable count, read off the real verb's payload."""
    count = next(
        row['count'] for row in result['spec_surface_states'] if row['derivation_status'] == SURFACE_UNREADABLE
    )
    # The payload is an untyped dict, so the row value arrives as Any; the
    # int() is the narrowing this function's return type promises, not a coercion
    # of a value that might not be one.
    return int(count)


def test_the_own_unreadable_tally_changed_over_a_sibling_bearing_population(plan_context):
    # One own spec, readable; one SIBLING spec unreadable. The shared list is what
    # the two rules disagree about, and the shipped side is the real verb's own
    # output — not a re-typed copy of its expression.
    _write_status(plan_context, [_row('PLAN-01')])
    _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
    broken = _epic_dir(plan_context, SIBLING_SLUG) / 'plans' / 'PLAN-77-broken.md'
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_bytes(b'\xff\xfe \xff')

    result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

    pre_fix = _pre_fix_own_unreadable_count(result['unreadable'])
    shipped = _own_unreadable_tally(result)

    assert pre_fix == 1, 'the negative fixture no longer reproduces the pre-fix tally'
    assert shipped == 0, 'no OWN spec was unreadable, so the own tally is zero'
    assert pre_fix != shipped, 'the shipped verb agrees with the pre-fix expression, so the fix is not in force'


def test_the_own_unreadable_tally_agrees_when_no_sibling_is_registered(plan_context):
    # Matched partner over the population the pre-existing invariant test uses
    # (no sibling epic): the two rules AGREE there, which is precisely why that
    # test could not observe the defect and why the sibling fixture was added.
    _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
    _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
    broken = _epic_dir(plan_context) / 'plans' / 'PLAN-02-broken.md'
    broken.write_bytes(b'\xff\xfe \xff')

    result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

    assert _pre_fix_own_unreadable_count(result['unreadable']) == _own_unreadable_tally(result) == 1, (
        'with no sibling contributing, both rules return the own count — the agreement '
        'that made the sibling-free fixture blind'
    )


def _pre_fix_comparable(claim) -> bool:
    """The pre-fix predicate: comparability from the RESOLVED set, ungated.

    Takes the claim directly so the resolved entries are read the way the pre-fix
    ``_spec_record`` exposed them — before the admits gate withheld them.
    """
    return bool(_orch._claimed_paths(claim))


def test_the_comparable_predicate_changed_for_a_derived_spec_that_resolves_paths(tmp_path):
    """The one shape that separates the two rules: DERIVED and resolving.

    The shipped side is ``_spec_record``'s own output, so reverting the gate turns
    this red. A spec that resolves nothing is excluded by both rules and cannot
    witness the change — pinned below as the matched negative, alongside a
    declarative positive so the fix cannot pass by excluding everything.
    """
    spec = tmp_path / 'PLAN-01-derived.md'
    spec.write_text(
        '# PLAN-01\n\n## Expected Surface\n\n'
        '- DERIVED from the plans this one supersedes.\n'
        f'- OBSERVED: `{SHARED_PATH}` — `f`\n',
        encoding='utf-8',
    )
    claim = _orch._spec_claim(spec, PROJECT_ROOT)
    record = _orch._spec_record(SLUG, spec, PROJECT_ROOT)

    assert claim is not None and claim.spec_class == SURFACE_DERIVED
    assert _pre_fix_comparable(claim) is True, (
        'the fixture is only load-bearing if the derived spec DOES resolve a path'
    )
    assert record['paths'] == set(), 'a derived spec must contribute no comparable path however many it resolves'


def test_the_comparable_predicate_is_unchanged_for_the_two_non_witnessing_shapes(tmp_path):
    # Matched controls for the test above: neither shape can distinguish the two
    # rules, so a fix that narrowed everything, or nothing, would still pass here.
    derived_empty = tmp_path / 'empty' / 'PLAN-02-derived.md'
    derived_empty.parent.mkdir(parents=True, exist_ok=True)
    derived_empty.write_text(
        '# PLAN-02\n\n## Expected Surface\n\n- DERIVED, and nothing resolvable.\n',
        encoding='utf-8',
    )
    declarative = tmp_path / 'declarative' / 'PLAN-03-alpha.md'
    declarative.parent.mkdir(parents=True, exist_ok=True)
    declarative.write_text(
        f'# PLAN-03\n\n## Expected Surface\n\n- OBSERVED: `{SHARED_PATH}` — `f`\n',
        encoding='utf-8',
    )

    empty_record = _orch._spec_record(SLUG, derived_empty, PROJECT_ROOT)
    declarative_record = _orch._spec_record(SLUG, declarative, PROJECT_ROOT)

    assert empty_record['derivation_status'] == SURFACE_DERIVED
    assert empty_record['paths'] == set(), 'both rules exclude a derived spec resolving nothing'
    assert declarative_record['derivation_status'] == SURFACE_DECLARATIVE
    assert declarative_record['paths'] == {SHARED_PATH}, (
        'the gate must not narrow the declarative case — without this the fix could pass '
        'by withholding paths from everything'
    )


def test_a_spec_whose_bytes_are_not_utf8_is_unreadable_in_both_verbs(tmp_path):
    """The decode route must reach ``unreadable`` rather than escaping as an error.

    ``read_text`` raises ``UnicodeDecodeError`` — a ``ValueError``, not an
    ``OSError`` — so a reader catching only ``OSError`` let this case propagate,
    leaving ``unreadable`` reachable through the open-failure route alone. Both
    entry points are pinned, because only one of them re-read the file itself and
    the two must agree about the same spec.
    """
    spec = tmp_path / 'PLAN-01-broken.md'
    spec.write_bytes(b'\xff\xfe not valid utf-8 \xff')

    assert _orch._spec_claim(spec, PROJECT_ROOT) is None
    assert _orch._spec_record(SLUG, spec, PROJECT_ROOT) is None
    assert _orch._surface_state(spec, PROJECT_ROOT) == (SURFACE_UNREADABLE, None)


# =============================================================================
# Documentation synchronization — hand-maintained vocabularies restated in docs
# =============================================================================
#
# Each documentation block below restates a set this module declares, without a
# check tying the restatement to its declaring source — a member added to the
# code and left behind in the prose (or the reverse) could drift silently while
# every existing test stayed green. This is not asserted as an exhaustive list
# of every such restatement in the repository; it is the set this module's
# tests pin:
#
# - ``persona-plan-orchestrator/standards/orchestration-model.md``
#   § "What each status means" — a status -> bucket table restating
#   ``VALID_STATUS_VOCABULARY`` and the three partitions it is built from. The
#   existing status test reads ``plan-orchestrator/SKILL.md``, never this table.
# - ``plan-orchestrator/workflow/orchestrate.md`` § the candidate schema — the
#   ``candidate_kind`` x derivation-state enumeration written as PROSE in the
#   Step 4 disjointness bullet, restating ``CANDIDATE_KINDS`` and
#   ``CANDIDATE_DERIVATION_STATES``. The existing candidate tests assert on the
#   verb's OUTPUT, never on this document.
# - ``plan-orchestrator/workflow/orchestrate.md`` § Output — the same two axes
#   again, this time spelled out literally as the TOON ROW BLOCKS of the ``next``
#   verb's report shape (``candidate_population[3]{...}`` and
#   ``candidate_derivation_states[9]{...}``). This is the restatement a reader
#   consults for the output contract, and it is a SEPARATE population from the
#   prose sentence above: the prose anchor is the backticked token
#   ``candidate_derivation_states[]``, which the unbackticked ``[9]``-bearing row
#   header never matches, so pinning the sentence left these rows pinned by
#   nothing — their stale counts and stale names would survive a change to either
#   declaring tuple.
# - ``persona-plan-orchestrator/standards/orchestration-model.md``
#   § "Re-Grounding Verdict Field" — the ``staleness_basis`` table restating
#   ``STALENESS_BASES``, the closed six-member staleness vocabulary. The existing
#   staleness tests assert against the tuple and against the verb's OUTPUT, never
#   against this table, so a basis added or renamed in one source left the other
#   silently wrong.
#
# Every comparison below is a set EQUALITY, so a member added to the code and a
# member left behind in the prose each fail — a membership test could only ever
# prove presence. Each parsed population is guarded non-empty at IMPORT, the way
# ``test_inbox_delivery.py`` guards its roster rows: a parse that silently
# yielded nothing would make every equality here trivially true, which is the
# same vacuous-green the blocks are being tied down to prevent.

LIVE_PLAN_STATUSES = _orch.LIVE_PLAN_STATUSES
SHIPPED_PLAN_STATUSES = _orch.SHIPPED_PLAN_STATUSES
CLOSED_UNSHIPPED_PLAN_STATUSES = _orch.CLOSED_UNSHIPPED_PLAN_STATUSES
VALID_STATUS_VOCABULARY = _orch.VALID_STATUS_VOCABULARY

_ORCHESTRATION_MODEL_DOC = (
    MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'persona-plan-orchestrator' / 'standards' / 'orchestration-model.md'
)
_ORCHESTRATE_DOC = MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'plan-orchestrator' / 'workflow' / 'orchestrate.md'

#: The table's heading, read verbatim from the deliverable: the walk is a
#: heading-equality match, so a heading paraphrased here finds nothing.
_STATUS_TABLE_HEADING = '### What each status means'

#: A ``###`` heading does NOT start with ``'## '`` (its third character is a
#: hash, not a space), so the sibling-section stop prefix has to be named
#: alongside the top-level one or the walk runs past the end of the table.
_STATUS_TABLE_STOPS = ('## ', '### ')

#: The bucket label each declaring set is written as in the table's third
#: column. This map is the ONE hand-maintained join in the check, and it is
#: unavoidable: a bucket label is prose and cannot be derived from a tuple name.
#: What keeps it honest is that the parsed label set is asserted EQUAL to these
#: keys, so a relabelled or added bucket fails here rather than quietly dropping
#: its rows out of every comparison below.
_BUCKET_TO_DECLARING_SET = {
    'LIVE': LIVE_PLAN_STATUSES,
    'TERMINAL, shipped': SHIPPED_PLAN_STATUSES,
    'TERMINAL, closed unshipped': CLOSED_UNSHIPPED_PLAN_STATUSES,
}

#: ``| `status` | what the row's work is | Bucket |``. The first cell is
#: backticked and the third is the bucket label; the header and divider rows
#: carry no backticked first cell, so neither matches.
_STATUS_ROW_RE = re.compile(r'^\|\s*`([^`]+)`\s*\|[^|]*\|\s*([^|]+?)\s*\|\s*$')

#: The staleness-basis table's enclosing heading, read verbatim from the
#: deliverable: the walk is a heading-equality match, so a heading paraphrased
#: here finds nothing — and ``section_lines`` raises on an absent heading, which
#: is the first of the two fail-loud routes this parse needs.
_STALENESS_TABLE_HEADING = '### Re-Grounding Verdict Field'

#: A ``###`` heading does NOT start with ``'## '``, so the sibling-section stop
#: prefix has to be named alongside the top-level one — the same clause the
#: status table above needs, for the same reason.
_STALENESS_TABLE_STOPS = ('## ', '### ')

#: The basis table's own header row, matched on the two backticked column names.
#: The section carries THREE tables — the key-grammar table, the admission table,
#: and this one — so anchoring on "the first table in the section" would parse
#: the wrong one. Requiring exactly one match is what makes a reworded or
#: duplicated header loud instead of silently re-pointing the parse.
_STALENESS_HEADER_RE = re.compile(r'^\|\s*`staleness_basis`\s*\|\s*`stale`\s*\|')

#: The divider row between a markdown table's header and its first data row. It
#: is the one ``|``-led line inside the table that legitimately carries no basis
#: token, so it is skipped explicitly rather than swept up by a lenient row
#: pattern that would also swallow a genuinely malformed row.
_TABLE_DIVIDER_RE = re.compile(r'^\|[\s\-:|]+\|\s*$')

#: One data row of the basis table: the basis token, backticked, in the first
#: cell. Only the ``staleness_basis`` column is read — the column the production
#: tuple is the other copy of.
_STALENESS_ROW_RE = re.compile(r'^\|\s*`([a-z_]+)`\s*\|')

#: The token the candidate-schema sentence is anchored on. Both runs below are
#: searched FROM it rather than from the top of the document, so a same-shaped
#: run elsewhere in the file can never be read as this schema.
_SCHEMA_ANCHOR = '`candidate_derivation_states[]`'

#: The two enumerations that sentence writes, each matched as a WHOLE RUN rather
#: than member by member — a slash-separated run of backticked tokens
#: immediately before the word ``tally``, and the parenthesised comma-separated
#: run immediately after ``per `candidate_kind```. Matching the run is what makes
#: the comparison an equality: a per-member search would prove presence and could
#: never show that the prose names nothing extra.
_SCHEMA_STATES_RE = re.compile(r'((?:`[^`]+`\s*/\s*)+`[^`]+`)\s+tally')
_SCHEMA_KINDS_RE = re.compile(r'per `candidate_kind`\s*\(((?:`[^`]+`(?:,\s*)?)+)\)')
_BACKTICKED_RE = re.compile(r'`([^`]+)`')

#: The section the ``next`` verb's report shape is written in. The row blocks
#: below are read from INSIDE this section rather than from the whole document,
#: for the same reason the prose runs above are searched from their anchor: a
#: same-shaped block added elsewhere in the file must never be read as the report
#: shape. ``section_lines`` raises when the heading is renamed, so this anchor
#: cannot silently stop matching the way an absent substring would.
_REPORT_SHAPE_HEADING = '## Output'

#: A TOON uniform-array header — ``name[N]{col,col,...}:`` — matched at LINE
#: START. That is what separates a row block from the prose restatements of the
#: same field names elsewhere in the document, which are backticked, sit
#: mid-sentence, and write empty brackets (``candidate_derivation_states[]``).
_REPORT_HEADER_RE = re.compile(r'^(\w+)\[(\d+)\]\{([^}]*)\}:\s*$')


def _parse_report_block(field: str) -> tuple[int, list[str], list[list[str]]]:
    """Return ``(declared_count, columns, rows)`` for one report-shape row block.

    ``declared_count`` is the ``[N]`` the header writes; it is returned
    SEPARATELY from the rows because it is a separate claim — a header can
    declare nine rows and then write eight, and only comparing both to the real
    cardinality catches that.

    ``columns`` is the ``{...}`` column list, returned so a caller reading a cell
    by position can assert the header puts that column there: a column order
    swapped in the document would otherwise silently re-point every positional
    read at the wrong axis.

    An absent header returns an empty block, which the import-time guard below
    turns into a loud failure rather than an equality over nothing.
    """
    body = section_lines(_ORCHESTRATE_DOC.read_text(encoding='utf-8'), _REPORT_SHAPE_HEADING)
    for index, line in enumerate(body):
        header = _REPORT_HEADER_RE.match(line)
        if header is None or header.group(1) != field:
            continue
        columns = [column.strip() for column in header.group(3).split(',')]
        rows: list[list[str]] = []
        for row_line in body[index + 1 :]:
            if not row_line.startswith('  ') or not row_line.strip():
                break
            rows.append([cell.strip() for cell in row_line.strip().split(',')])
        return int(header.group(2)), columns, rows
    return 0, [], []


def _parse_status_table() -> list[tuple[str, str]]:
    """Return ``(status, bucket)`` for every DATA row of the status table."""
    body = section_lines(
        _ORCHESTRATION_MODEL_DOC.read_text(encoding='utf-8'),
        _STATUS_TABLE_HEADING,
        stop_prefixes=_STATUS_TABLE_STOPS,
    )
    matches = (_STATUS_ROW_RE.match(line) for line in body)
    return [(match.group(1), match.group(2)) for match in matches if match]


def _parse_staleness_basis_table(text: str) -> list[str]:
    """Return the ``staleness_basis`` token of every data row, in document order.

    Parameterized on the document TEXT rather than reading the real file itself,
    so the parse can be pointed at a fixture. That is what lets the controls below
    exercise the parse's own failure modes and witness a drifted table — a parse
    wired to one path can only ever be asserted green against that path, which is
    the shape that leaves a lock-step check unable to fail.

    Fails loudly rather than returning a short list. An absent section heading
    (raised by ``section_lines``), an unlocatable or duplicated table header, and
    an unparsable data row each raise, because every one of them shrinks the
    documented vocabulary — and a shortened list read as the document's own
    answer would make the equality below report agreement with a tuple it never
    compared against. The import-time guard covers the remaining empty-body case.
    """
    body = section_lines(text, _STALENESS_TABLE_HEADING, stop_prefixes=_STALENESS_TABLE_STOPS)
    headers = [index for index, line in enumerate(body) if _STALENESS_HEADER_RE.match(line)]
    if len(headers) != 1:
        raise AssertionError(
            f'{len(headers)} `staleness_basis` table header(s) found under '
            f'{_STALENESS_TABLE_HEADING!r} — expected exactly one. A header that moved, was '
            'reworded, or was duplicated leaves the lock-step check with nothing (or two things) '
            'to compare, which must fail rather than read as an empty set that trivially matches.'
        )
    tokens: list[str] = []
    for line in body[headers[0] + 1 :]:
        if not line.startswith('|'):
            break
        if _TABLE_DIVIDER_RE.match(line):
            continue
        match = _STALENESS_ROW_RE.match(line)
        if match is None:
            raise AssertionError(
                'a row of the `staleness_basis` table does not carry a backtick-quoted token in '
                f'its first cell: {line!r}. An unparsable row must fail loudly, never be skipped '
                'into a silently shortened vocabulary.'
            )
        tokens.append(match.group(1))
    return tokens


def _staleness_table_document(bases: tuple[str, ...]) -> str:
    """A minimal document carrying a basis table over the supplied tokens.

    The fixture builder for the controls below. Built FROM the tokens it is
    handed rather than from a transcribed copy of the vocabulary, so a control
    that drops or reorders a member witnesses that drift and nothing else.
    """
    return '\n'.join(
        [
            _STALENESS_TABLE_HEADING,
            '',
            '| `staleness_basis` | `stale` | What it establishes |',
            '|---|---|---|',
            *(f'| `{basis}` | false | fixture row |' for basis in bases),
            '',
            '## The Next Section',
        ]
    )


def _parse_candidate_schema() -> tuple[list[str], list[str]]:
    """Return the ``(states, kinds)`` the candidate-schema sentence enumerates.

    Both are empty when the anchor or either run is absent, which the
    import-time guard below turns into a loud failure rather than an equality
    over nothing.
    """
    text = _ORCHESTRATE_DOC.read_text(encoding='utf-8')
    anchor = text.find(_SCHEMA_ANCHOR)
    if anchor == -1:
        return [], []
    states = _SCHEMA_STATES_RE.search(text, anchor)
    kinds = _SCHEMA_KINDS_RE.search(text, anchor)
    return (
        _BACKTICKED_RE.findall(states.group(1)) if states else [],
        _BACKTICKED_RE.findall(kinds.group(1)) if kinds else [],
    )


_STATUS_TABLE_ROWS: list[tuple[str, str]] = _parse_status_table()
_STALENESS_BASIS_ROWS: list[str] = _parse_staleness_basis_table(_ORCHESTRATION_MODEL_DOC.read_text(encoding='utf-8'))
_SCHEMA_STATES, _SCHEMA_KINDS = _parse_candidate_schema()
_POPULATION_DECLARED, _POPULATION_COLUMNS, _POPULATION_ROWS = _parse_report_block('candidate_population')
_STATES_DECLARED, _STATES_COLUMNS, _STATES_ROWS = _parse_report_block('candidate_derivation_states')

# Guarded at IMPORT, ahead of every comparison below, because each of these
# populations is the thing those comparisons range over. An empty parse is not a
# documentation block with nothing in it — it is a parse that stopped matching
# the document, and it would make every equality below pass over empty sets.
assert _STATUS_TABLE_ROWS, (
    f'no data row parsed from {_ORCHESTRATION_MODEL_DOC.name} § {_STATUS_TABLE_HEADING!r} — '
    f'the status-table comparisons below would range over an empty set and pass without checking anything'
)
assert _STALENESS_BASIS_ROWS, (
    f'no data row parsed from the `staleness_basis` table in {_ORCHESTRATION_MODEL_DOC.name} § '
    f'{_STALENESS_TABLE_HEADING} — the lock-step comparison below would range over an empty set '
    f'and pass without checking anything'
)
assert _SCHEMA_STATES and _SCHEMA_KINDS, (
    f'the candidate schema in {_ORCHESTRATE_DOC.name} yielded {len(_SCHEMA_KINDS)} kind(s) and '
    f'{len(_SCHEMA_STATES)} state(s) from the anchor {_SCHEMA_ANCHOR} — the schema comparisons '
    f'below would range over an empty set and pass without checking anything'
)
assert _POPULATION_ROWS and _STATES_ROWS, (
    f'the report shape in {_ORCHESTRATE_DOC.name} § {_REPORT_SHAPE_HEADING!r} yielded '
    f'{len(_POPULATION_ROWS)} candidate_population row(s) and {len(_STATES_ROWS)} '
    f'candidate_derivation_states row(s) — the report-shape comparisons below would range over '
    f'an empty set and pass without checking anything'
)


class TestStatusTableIsSynchronizedWithItsDeclaringSets:
    """The table restates ``VALID_STATUS_VOCABULARY`` and its three partitions."""

    def test_the_table_names_exactly_the_status_vocabulary(self):
        """Both directions: a status added to the code, and one left behind here."""
        documented = {status for status, _ in _STATUS_TABLE_ROWS}

        assert documented == set(VALID_STATUS_VOCABULARY), (
            f'the {len(_STATUS_TABLE_ROWS)}-row table and the {len(VALID_STATUS_VOCABULARY)}-member '
            f'vocabulary disagree — undocumented: {sorted(set(VALID_STATUS_VOCABULARY) - documented)}, '
            f'documented but not declared: {sorted(documented - set(VALID_STATUS_VOCABULARY))}'
        )
        assert len(_STATUS_TABLE_ROWS) == len(documented), (
            f'{len(_STATUS_TABLE_ROWS)} row(s) name only {len(documented)} distinct status(es): '
            'a status is listed twice, so the set equality above is weaker than the row count suggests'
        )

    def test_every_row_sits_in_the_bucket_its_declaring_set_puts_it_in(self):
        """The partition half: naming the status is not placing it correctly.

        Asserted per bucket rather than over the flattened union, because a
        status moved from one bucket to another leaves the union untouched — and
        the bucket is what drives Ordered-Queue membership and the completeness
        gap marker, so a mis-bucketed row misdirects both consumers.
        """
        labels = {bucket for _, bucket in _STATUS_TABLE_ROWS}
        assert labels == set(_BUCKET_TO_DECLARING_SET), (
            f'the table uses bucket label(s) {sorted(labels)} against the {len(_BUCKET_TO_DECLARING_SET)} '
            f'this check knows: {sorted(_BUCKET_TO_DECLARING_SET)} — an unknown label would drop its rows '
            'out of every per-bucket comparison below'
        )

        by_bucket: dict[str, set[str]] = {}
        for status, bucket in _STATUS_TABLE_ROWS:
            by_bucket.setdefault(bucket, set()).add(status)

        for bucket, declared in _BUCKET_TO_DECLARING_SET.items():
            assert by_bucket[bucket] == set(declared), (
                f'bucket {bucket!r} documents {sorted(by_bucket[bucket])} but its declaring set holds '
                f'{sorted(declared)}'
            )


class TestStalenessBasisTableIsSynchronizedWithItsDeclaringTuple:
    """The table restates ``STALENESS_BASES``, the closed staleness vocabulary.

    The vocabulary is authored twice — as the production tuple and as this
    table's first column — and until this class nothing held the two equal: the
    staleness tests assert against the tuple and against the verb's payload, and
    never open the document at all. A basis added or renamed in one source
    therefore left the other silently wrong, which is the doc-contract-divergence
    shape.

    The remedy is a parse of the shipped table rather than a generator that
    writes both artifacts, so no build step is added: the document stays the
    hand-written normative home it already is, and the drift is caught at test
    time instead of being prevented at author time.
    """

    def test_the_table_names_exactly_the_declared_bases_in_declared_order(self):
        """Set AND order: the tuple's order is the reporting order of the tally."""
        assert _STALENESS_BASIS_ROWS == list(STALENESS_BASES), (
            f'the {len(_STALENESS_BASIS_ROWS)}-row table and the {len(STALENESS_BASES)}-member '
            f'tuple disagree — undocumented: {sorted(set(STALENESS_BASES) - set(_STALENESS_BASIS_ROWS))}, '
            f'documented but not declared: {sorted(set(_STALENESS_BASIS_ROWS) - set(STALENESS_BASES))}, '
            f'documented order {_STALENESS_BASIS_ROWS} against declared {list(STALENESS_BASES)}. '
            'The order is load-bearing: the tuple is the reporting order of '
            '`staleness_basis_tally`, so a reordered table misstates the payload a reader is '
            'holding it beside.'
        )

    def test_the_fixture_builder_round_trips_the_real_vocabulary(self):
        # The controls below drift a fixture and require the parse to notice. That
        # only witnesses drift if the UNDRIFTED fixture round-trips first —
        # otherwise a builder or parser the two disagree about would make every
        # drift control pass for the wrong reason.
        assert _parse_staleness_basis_table(_staleness_table_document(STALENESS_BASES)) == list(STALENESS_BASES)

    def test_a_dropped_row_is_detected(self):
        # Matched positive control for the equality above, which is green over the
        # shipped document: this proves that green is a measured pass rather than
        # a parse that cannot disagree.
        assert len(STALENESS_BASES) > 1, 'a single-member vocabulary cannot witness a dropped row'
        parsed = _parse_staleness_basis_table(_staleness_table_document(STALENESS_BASES[:-1]))

        assert parsed != list(STALENESS_BASES)
        assert set(STALENESS_BASES) - set(parsed) == {STALENESS_BASES[-1]}

    def test_a_reordered_table_is_detected(self):
        # The order half, which a set comparison cannot reach: the same members in
        # a different order is precisely the drift that leaves every membership
        # check green while the documented reporting order no longer matches the
        # tally's.
        assert len(STALENESS_BASES) > 1, 'a single-member vocabulary cannot witness a reordering'
        reordered = tuple(reversed(STALENESS_BASES))
        parsed = _parse_staleness_basis_table(_staleness_table_document(reordered))

        assert set(parsed) == set(STALENESS_BASES), 'the fixture must differ only in ORDER'
        assert parsed != list(STALENESS_BASES)

    def test_an_absent_section_heading_fails_loudly(self):
        # The first of the three fail-loud routes. An unreadable table must never
        # resolve to an empty set: an empty documented vocabulary compared against
        # a tuple would be reported as a mismatch only for as long as the tuple is
        # non-empty, and it says nothing at all about the shipped document.
        with pytest.raises(AssertionError, match='Heading not found'):
            _parse_staleness_basis_table('# Some other document\n\n## Elsewhere\n')

    def test_an_absent_table_header_fails_loudly(self):
        without_table = '\n'.join(
            [
                _STALENESS_TABLE_HEADING,
                '',
                'Prose only — the basis table was reworded away.',
                '',
                '## The Next Section',
            ]
        )

        with pytest.raises(AssertionError, match='table header'):
            _parse_staleness_basis_table(without_table)

    def test_a_duplicated_table_header_fails_loudly(self):
        # The other arm of the same exactly-one requirement: two headers means the
        # parse would silently pick one of them, and which one it picked would
        # decide the answer.
        doubled = _staleness_table_document(STALENESS_BASES).replace(
            '## The Next Section',
            '| `staleness_basis` | `stale` | What it establishes |\n|---|---|---|\n\n## The Next Section',
        )

        with pytest.raises(AssertionError, match='table header'):
            _parse_staleness_basis_table(doubled)

    def test_a_malformed_row_fails_loudly_rather_than_being_skipped(self):
        # The row-level route. A lenient parse would skip this line and return a
        # vocabulary one member short — a SHORTER list that still looks like the
        # document's own answer, which is the failure the raise exists to prevent.
        malformed = _staleness_table_document(STALENESS_BASES).replace(
            f'| `{STALENESS_BASES[1]}` |',
            f'| {STALENESS_BASES[1]} |',
            1,
        )

        with pytest.raises(AssertionError, match='does not carry a backtick-quoted token'):
            _parse_staleness_basis_table(malformed)


class TestCandidateSchemaIsSynchronizedWithItsDeclaringTuples:
    """The schema sentence restates both axes of the candidate cross-product."""

    def test_the_schema_names_exactly_the_candidate_kinds_in_declared_order(self):
        assert _SCHEMA_KINDS == list(CANDIDATE_KINDS), (
            f'the schema names {_SCHEMA_KINDS} against the declared {list(CANDIDATE_KINDS)}'
        )

    def test_the_schema_names_exactly_the_derivation_states_in_declared_order(self):
        assert _SCHEMA_STATES == list(CANDIDATE_DERIVATION_STATES), (
            f'the schema names {_SCHEMA_STATES} against the declared {list(CANDIDATE_DERIVATION_STATES)}'
        )

    def test_the_documented_axes_span_the_cross_product_the_verb_emits(self, plan_context):
        """The two axes joined, and compared against the real payload's rows.

        The axes are checked against the declaring tuples above; this closes the
        loop to the OUTPUT, so the document is tied to what a caller actually
        receives rather than only to the constants behind it.
        """
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        emitted = [(row['candidate_kind'], row['derivation_status']) for row in result['candidate_derivation_states']]
        documented = [(kind, state) for kind in _SCHEMA_KINDS for state in _SCHEMA_STATES]
        assert documented, 'the documented cross-product is empty — the import guard should have caught this'
        assert emitted == documented, (
            f'the verb emits {len(emitted)} (kind, state) row(s) and the document spans '
            f'{len(documented)}: only in emitted {sorted(set(emitted) - set(documented))}, '
            f'only in the document {sorted(set(documented) - set(emitted))}'
        )


class TestReportShapeRowsAreSynchronizedWithItsDeclaringTuples:
    """The ``next`` verb's report shape spells both axes out a SECOND time.

    The class above pins the PROSE restatement of the same cross-product, and
    pinning it does nothing for these rows: the prose is reached through the
    backticked ``candidate_derivation_states[]`` anchor, which the unbackticked
    ``candidate_derivation_states[9]{...}`` row header never matches. So a kind
    or state added to either declaring tuple forced an update to the sentence
    and changed the verb's output — both caught — while the output contract a
    reader actually consults kept its stale counts and stale names.

    Each block is pinned on three axes, because they fail independently: the
    COLUMN list (a swapped column order silently re-points every positional read
    at the wrong axis), the declared ``[N]`` (a count that outran its own rows),
    and the row cells themselves.
    """

    def test_the_population_block_names_exactly_the_candidate_kinds_in_declared_order(self):
        assert _POPULATION_COLUMNS == ['candidate_kind', 'population'], (
            f'the candidate_population header declares columns {_POPULATION_COLUMNS} — the kind is '
            'read from column 0 below, so a reordered or renamed header would compare the wrong cell'
        )

        documented = [row[0] for row in _POPULATION_ROWS]
        assert documented == list(CANDIDATE_KINDS), (
            f'the report shape names {documented} against the declared {list(CANDIDATE_KINDS)}'
        )
        assert _POPULATION_DECLARED == len(_POPULATION_ROWS) == len(CANDIDATE_KINDS), (
            f'the header declares {_POPULATION_DECLARED} row(s), {len(_POPULATION_ROWS)} follow it, '
            f'and {len(CANDIDATE_KINDS)} kind(s) are declared — all three must agree'
        )

    def test_the_derivation_state_block_spans_the_declared_cross_product_in_order(self):
        assert _STATES_COLUMNS == ['candidate_kind', 'derivation_status', 'count'], (
            f'the candidate_derivation_states header declares columns {_STATES_COLUMNS} — the pair is '
            'read from columns 0 and 1 below, so a reordered or renamed header would compare the '
            'wrong cells'
        )

        documented = [(row[0], row[1]) for row in _STATES_ROWS]
        expected = [(kind, state) for kind in CANDIDATE_KINDS for state in CANDIDATE_DERIVATION_STATES]
        assert documented == expected, (
            f'the report shape spans {len(documented)} (kind, state) row(s) and the declaring tuples '
            f'span {len(expected)}: only in the document {sorted(set(documented) - set(expected))}, '
            f'only in the tuples {sorted(set(expected) - set(documented))}'
        )
        assert _STATES_DECLARED == len(_STATES_ROWS) == len(expected), (
            f'the header declares {_STATES_DECLARED} row(s), {len(_STATES_ROWS)} follow it, and the '
            f'cross-product holds {len(expected)} — all three must agree'
        )

    def test_the_documented_report_rows_equal_the_rows_the_verb_emits(self, plan_context):
        """The loop closed to the OUTPUT, not only to the constants behind it.

        The report shape is the contract a caller reads before consuming the
        payload, so it is tied to the payload itself: the equality above proves
        the document agrees with the declaring tuples, and this proves the
        payload does too — a forwarding path that dropped or reordered a row
        would satisfy the first and fail here.
        """
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        emitted_kinds = [row['candidate_kind'] for row in result['candidate_population']]
        assert emitted_kinds == [row[0] for row in _POPULATION_ROWS], (
            f'the verb emits candidate_population for {emitted_kinds} and the report shape documents '
            f'{[row[0] for row in _POPULATION_ROWS]}'
        )

        emitted_pairs = [
            (row['candidate_kind'], row['derivation_status']) for row in result['candidate_derivation_states']
        ]
        documented_pairs = [(row[0], row[1]) for row in _STATES_ROWS]
        assert emitted_pairs == documented_pairs, (
            f'the verb emits {len(emitted_pairs)} candidate_derivation_states row(s) and the report '
            f'shape documents {len(documented_pairs)}: only in emitted '
            f'{sorted(set(emitted_pairs) - set(documented_pairs))}, only in the document '
            f'{sorted(set(documented_pairs) - set(emitted_pairs))}'
        )


# =============================================================================
# corpus cross-check — a store-shaped regression and the overlap threshold
# =============================================================================
#
# The gate tests above each seed one sibling spec. The fixture here has the
# shape of a real store instead: several archived sibling epics, one active
# sibling epic whose only non-comparable spec is not in flight, one comparable
# live plan, and a queried epic with two declarative specs. Before the gate
# population existed, a store of this shape refused every candidate.

_STORE_ARCHIVED_SLUGS = ('fixture-archived-a', 'fixture-archived-b', 'fixture-archived-c')

#: The one non-comparable spec of the active sibling epic, and its row.
_STORE_ACTIVE_BLOCKER_ID = 'PLAN-21'

#: The non-comparable spec of the first archived sibling epic.
_STORE_ARCHIVED_PROSE_ID = 'PLAN-12'

_STORE_OWN_SPECS = (epic_spec_name('PLAN-01', SLUG), epic_spec_name('PLAN-02', SLUG))


def _store_root(plan_context, *, archived: bool = False) -> Path:
    """One of the two orchestrator store roots of the fixture."""
    return Path(plan_context.fixture_dir) / ('archived-orchestrators' if archived else 'orchestrator')


def _blocking_entry(slug: str, plan_id: str, state: str) -> str:
    """The ``blocking_candidates`` entry of one sibling spec in ``state``."""
    return f'{CANDIDATE_KIND_SIBLING_EPIC_SPEC}:{slug}/{epic_spec_name(plan_id, slug)}:{state}'


def _seed_store(plan_context) -> None:
    """Materialise the store-shaped fixture and check that it landed.

    The counts asserted here are the fixture's own: four sibling epics and ten
    sibling specs on disk. A fixture that did not land would leave every
    payload assertion in the callers checking an empty store.
    """
    write_epic_tree(
        _store_root(plan_context),
        SLUG,
        phase='orchestrating',
        plans=[('PLAN-01', 'staged', _surface(SHARED_PATH)), ('PLAN-02', 'staged', _surface(OTHER_PATH))],
    )
    for slug in _STORE_ARCHIVED_SLUGS:
        write_epic_tree(
            _store_root(plan_context, archived=True),
            slug,
            phase='closed',
            plans=[
                ('PLAN-11', 'shipped', _surface(OUTSIDE_PATH)),
                (_STORE_ARCHIVED_PROSE_ID, 'superseded', _DEFAULT_SURFACE),
            ],
        )
    write_epic_tree(
        _store_root(plan_context),
        SIBLING_SLUG,
        phase='orchestrating',
        plans=[
            (_STORE_ACTIVE_BLOCKER_ID, 'staged', _DEFAULT_SURFACE),
            ('PLAN-22', 'staged', _surface(OUTSIDE_PATH)),
            ('PLAN-23', 'retired', _surface(OUTSIDE_PATH)),
            ('PLAN-24', 'shipped', _surface(OUTSIDE_PATH)),
        ],
    )
    _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[OUTSIDE_PATH])

    sibling_dirs = [
        path
        for archived in (False, True)
        for path in sorted(_store_root(plan_context, archived=archived).iterdir())
        if path.is_dir() and path.name != SLUG
    ]
    sibling_specs = [spec for path in sibling_dirs for spec in sorted((path / 'plans').glob('PLAN-*.md'))]
    assert len(sibling_dirs) == 4, f'the fixture wrote {len(sibling_dirs)} sibling epic(s), expected 4'
    assert len(sibling_specs) == 10, f'the fixture wrote {len(sibling_specs)} sibling spec(s), expected 10'


class TestStoreShapedGateRegression:
    """Two own candidates judged against a store of mostly finished work."""

    def test_finished_and_idle_work_leaves_both_own_candidates_determinate(self, plan_context):
        _seed_store(plan_context)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['epics_scanned'] == 4
        assert _candidate_population(result)[CANDIDATE_KIND_SIBLING_EPIC_SPEC] == 10
        assert result['candidates_indeterminate'] == 4, 'the non-comparable sibling specs did not reach the scan'
        rows = _comparisons(result)
        assert sorted(rows) == sorted(_STORE_OWN_SPECS)
        assert [rows[spec]['comparison_determinate'] for spec in _STORE_OWN_SPECS] == [True, True]
        assert result['candidate_comparison_determinate'] is True
        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == {
            GATE_EXCLUDED_EPIC_ARCHIVED: 6,
            GATE_EXCLUDED_EPIC_CLOSED: 0,
            GATE_EXCLUDED_ROW_TERMINAL: 2,
            GATE_EXCLUDED_ROW_NOT_IN_FLIGHT: 2,
        }
        assert _excluded_for(result, CANDIDATE_KIND_CORPUS_SPEC) == {
            **_NO_EXCLUSION,
            GATE_EXCLUDED_ROW_NOT_IN_FLIGHT: 2,
        }

    def test_launching_the_one_non_comparable_sibling_refuses_both_own_candidates(self, plan_context):
        _seed_store(plan_context)
        _set_row_status(_store_root(plan_context) / SIBLING_SLUG, 'launched', _STORE_ACTIVE_BLOCKER_ID)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        blocker = _blocking_entry(SIBLING_SLUG, _STORE_ACTIVE_BLOCKER_ID, CANDIDATE_INDETERMINATE)
        rows = _comparisons(result)
        for spec in _STORE_OWN_SPECS:
            assert rows[spec]['comparison_determinate'] is False
            assert rows[spec]['blocking_candidates'] == blocker
            assert rows[spec]['reason'] != ''
        assert result['candidate_comparison_determinate'] is False

    def test_a_readable_non_comparable_spec_under_the_archived_root_refuses_nobody(self, plan_context):
        # The negative half of the pair below: the same spec, readable.
        _seed_store(plan_context)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        rows = _comparisons(result)
        assert [rows[spec]['blocking_candidates'] for spec in _STORE_OWN_SPECS] == ['', '']
        assert result['unreadable_count'] == 0

    def test_an_unreadable_spec_under_the_archived_root_refuses_both_own_candidates(self, plan_context):
        # The archived location does not shelter a spec file nothing could read.
        _seed_store(plan_context)
        slug = _STORE_ARCHIVED_SLUGS[0]
        spec = (
            _store_root(plan_context, archived=True) / slug / 'plans' / epic_spec_name(_STORE_ARCHIVED_PROSE_ID, slug)
        )
        assert spec.is_file(), f'the spec to break was not written: {spec}'
        spec.write_bytes(_UNDECODABLE)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        blocker = _blocking_entry(slug, _STORE_ARCHIVED_PROSE_ID, CANDIDATE_UNREADABLE)
        rows = _comparisons(result)
        for own in _STORE_OWN_SPECS:
            assert rows[own]['comparison_determinate'] is False
            assert rows[own]['blocking_candidates'] == blocker
        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC)[GATE_EXCLUDED_EPIC_ARCHIVED] == 5

    def test_a_zero_gate_overlap_rides_beside_the_population_and_the_exclusions(self, plan_context):
        _seed_store(plan_context)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        rows = _comparisons(result)
        assert [rows[spec]['gate_overlap_count'] for spec in _STORE_OWN_SPECS] == [0, 0]
        assert result['gate_overlap_matches'] == []
        assert _gate_population(result)[CANDIDATE_KIND_LIVE_PLAN] == 1
        assert result['gate_excluded_total'] == 12
        assert sum(row['count'] for row in result['gate_excluded']) == result['gate_excluded_total']


def _seed_overlap_pair(plan_context, sibling_status: str, sibling_paths: tuple[str, ...]) -> tuple[str, str]:
    """Seed one own spec and one sibling spec; return ``(own spec, sibling candidate name)``.

    The own spec declares :data:`SHARED_PATH` and :data:`OTHER_PATH`, so the
    number of files the pair shares is decided by ``sibling_paths`` alone.
    """
    write_epic_tree(
        _store_root(plan_context),
        SLUG,
        phase='orchestrating',
        plans=[('PLAN-01', 'staged', _surface(SHARED_PATH, OTHER_PATH))],
    )
    write_epic_tree(
        _store_root(plan_context),
        SIBLING_SLUG,
        phase='orchestrating',
        plans=[('PLAN-31', sibling_status, _surface(*sibling_paths))],
    )
    return epic_spec_name('PLAN-01', SLUG), f'{SIBLING_SLUG}/{epic_spec_name("PLAN-31", SIBLING_SLUG)}'


class TestOverlapPromptThreshold:
    """The prompt fires from two shared files on, and only against in-flight work."""

    def test_one_file_shared_with_an_in_flight_candidate_does_not_fire_the_prompt(self, plan_context):
        own, _ = _seed_overlap_pair(plan_context, 'launched', (SHARED_PATH, OUTSIDE_PATH))

        row = _comparisons(cmd_corpus_cross_check(_CROSS_CHECK_ARGS))[own]

        assert row['gate_overlap_count'] == 1
        assert row['max_shared_file_count'] == 1
        assert row['overlap_prompt_required'] is False

    def test_two_files_shared_with_an_in_flight_candidate_fire_the_prompt(self, plan_context):
        own, candidate = _seed_overlap_pair(plan_context, 'launched', (SHARED_PATH, OTHER_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        row = _comparisons(result)[own]
        assert row['max_shared_file_count'] == 2
        assert row['overlap_prompt_required'] is True
        assert [(match['spec'], match['candidate']) for match in result['gate_overlap_matches']] == [(own, candidate)]

    def test_two_files_shared_with_a_candidate_that_is_not_in_flight_do_not_fire_the_prompt(self, plan_context):
        own, candidate = _seed_overlap_pair(plan_context, 'staged', (SHARED_PATH, OTHER_PATH))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        row = _comparisons(result)[own]
        assert row['gate_overlap_count'] == 0
        assert row['max_shared_file_count'] == 0
        assert row['overlap_prompt_required'] is False
        scanned = [match for match in result['file_overlap_matches'] if match['candidate'] == candidate]
        assert [match['overlap_count'] for match in scanned] == [2], (
            'the overlap with the idle sibling must stay in the full match list the duplicate-work read uses'
        )
        assert result['gate_overlap_matches'] == []


class TestGateFailClosedControls:
    """Work that may be in flight and cannot be compared refuses every own candidate."""

    def _seed(self, plan_context, sibling_status: str) -> Path:
        write_epic_tree(
            _store_root(plan_context),
            SLUG,
            phase='orchestrating',
            plans=[('PLAN-01', 'staged', _surface(SHARED_PATH)), ('PLAN-02', 'staged', _surface(OTHER_PATH))],
        )
        return write_epic_tree(
            _store_root(plan_context),
            SIBLING_SLUG,
            phase='orchestrating',
            plans=[('PLAN-41', sibling_status, _DEFAULT_SURFACE)],
        )

    def test_an_in_flight_sibling_with_no_comparable_surface_refuses_every_own_row(self, plan_context):
        self._seed(plan_context, 'running')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert [row['comparison_determinate'] for row in result['spec_comparisons']] == [False, False]

    def test_the_same_sibling_on_a_finished_row_refuses_nobody(self, plan_context):
        # The near-miss for the two refusals in this class.
        self._seed(plan_context, 'shipped')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert [row['comparison_determinate'] for row in result['spec_comparisons']] == [True, True]

    def test_an_unreadable_row_is_treated_as_in_flight_and_refuses_every_own_row(self, plan_context):
        sibling_dir = self._seed(plan_context, 'shipped')
        _row_file(sibling_dir, 'PLAN-41').write_text(_NOT_JSON, encoding='utf-8')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        blocker = _blocking_entry(SIBLING_SLUG, 'PLAN-41', CANDIDATE_INDETERMINATE)
        assert [row['blocking_candidates'] for row in result['spec_comparisons']] == [blocker, blocker]
        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _NO_EXCLUSION


class TestUnreadStatusBlocksWhateverTheSurface:
    """A spec whose row or epic status could not be read blocks even with a comparable surface.

    Every fixture here gives the affected spec a declarative surface that
    overlaps nothing. Counted on its surface alone it would be a comparable
    gate candidate and refuse nobody, so each refusal below is owed to the
    failed read and to nothing else — and the scan tally, which still reports
    the spec ``comparable``, is asserted beside it to prove that.
    """

    def test_the_cases_and_the_spec_file_cover_the_whole_cause_vocabulary(self):
        # Coverage guard: a cause added to the vocabulary without a case here
        # fails loudly instead of going unexercised.
        causes = {case[2] for case in _GATE_FAIL_CLOSED_CASES} | {_orch.GATE_UNREAD_SPEC_FILE}

        assert causes == set(_orch.GATE_UNREAD_CAUSES)

    @pytest.mark.parametrize(
        ('mutate', 'cause'),
        [case[1:] for case in _GATE_FAIL_CLOSED_CASES],
        ids=[case[0] for case in _GATE_FAIL_CLOSED_CASES],
    )
    def test_a_comparable_sibling_spec_refuses_every_own_row_and_names_the_cause(self, plan_context, mutate, cause):
        _seed_two_own_specs(plan_context)
        epic_dir = _seed_gate_sibling(plan_context, 'shipped', surface_lines=_surface(OUTSIDE_PATH))
        readable = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)
        comparable_cell = (CANDIDATE_KIND_SIBLING_EPIC_SPEC, CANDIDATE_COMPARABLE)
        assert _candidate_tally(readable)[comparable_cell] == 1, 'the control needs a sibling with a comparable surface'
        assert [row['comparison_determinate'] for row in readable['spec_comparisons']] == [True, True]

        mutate(epic_dir)
        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        name = f'{SIBLING_SLUG}/{_PLANTED_SPEC}'
        assert _candidate_tally(result)[comparable_cell] == 1, 'the mutation must leave the surface itself comparable'
        assert _gate_tally(result)[comparable_cell] == 0
        assert _gate_tally(result)[(CANDIDATE_KIND_SIBLING_EPIC_SPEC, CANDIDATE_INDETERMINATE)] == 1
        assert result['gate_candidates_indeterminate'] == 1
        rows = result['spec_comparisons']
        assert len(rows) == 2, 'the own corpus did not materialize'
        for row in rows:
            assert row['comparison_determinate'] is False
            assert _blocking(row) == [_entry(CANDIDATE_KIND_SIBLING_EPIC_SPEC, name, CANDIDATE_INDETERMINATE)]
            assert f'{name} {CANDIDATE_INDETERMINATE} ({cause})' in row['reason']
        assert result['candidate_comparison_determinate'] is False

    def test_a_comparable_own_spec_on_an_unreadable_row_refuses_the_other_own_spec(self, plan_context):
        _seed_two_own_specs(plan_context)
        _row_file(_epic_dir(plan_context), 'PLAN-02').write_text(_NOT_JSON, encoding='utf-8')

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        rows = _comparisons(result)
        assert _candidate_tally(result)[(CANDIDATE_KIND_CORPUS_SPEC, CANDIDATE_COMPARABLE)] == 2, (
            'both own specs must keep a comparable surface'
        )
        blocker = _entry(CANDIDATE_KIND_CORPUS_SPEC, 'PLAN-02-beta.md', CANDIDATE_INDETERMINATE)
        assert _blocking(rows['PLAN-01-alpha.md']) == [blocker]
        assert _orch.GATE_UNREAD_ROW_FILE in rows['PLAN-01-alpha.md']['reason']
        assert _blocking(rows['PLAN-02-beta.md']) == [], 'a spec is never its own blocking candidate'

    def test_the_queried_epics_own_unreadable_header_refuses_nobody(self, plan_context):
        # The own header is not consulted for the own specs, so breaking it is
        # not a failed read the gate depends on.
        _seed_two_own_specs(plan_context)
        _break_header(_epic_dir(plan_context))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert result['status'] == 'success'
        assert _excluded_for(result, CANDIDATE_KIND_CORPUS_SPEC) == {
            **_NO_EXCLUSION,
            GATE_EXCLUDED_ROW_NOT_IN_FLIGHT: 2,
        }
        assert [row['comparison_determinate'] for row in result['spec_comparisons']] == [True, True]

    def test_a_closed_epic_shelters_a_readable_spec_whose_row_cannot_be_read(self, plan_context):
        # The carve-out: a closed epic excludes its readable specs before any
        # row is read, so the unreadable row file is never a failed read here.
        _seed_two_own_specs(plan_context)
        epic_dir = _seed_gate_sibling(plan_context, 'launched', phase='closed', surface_lines=_surface(OUTSIDE_PATH))
        _break_row_file(epic_dir)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        assert _excluded_for(result, CANDIDATE_KIND_SIBLING_EPIC_SPEC) == _only(GATE_EXCLUDED_EPIC_CLOSED)
        assert [row['comparison_determinate'] for row in result['spec_comparisons']] == [True, True]

    def test_an_unreadable_spec_file_in_a_closed_epic_names_the_spec_file(self, plan_context):
        # The other half of the carve-out: the closed phase does not shelter a
        # spec FILE nothing could read.
        _seed_two_own_specs(plan_context)
        epic_dir = _seed_gate_sibling(plan_context, 'launched', phase='closed', surface_lines=_surface(OUTSIDE_PATH))
        (epic_dir / 'plans' / _PLANTED_SPEC).write_bytes(_UNDECODABLE)

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        name = f'{SIBLING_SLUG}/{_PLANTED_SPEC}'
        for row in result['spec_comparisons']:
            assert _blocking(row) == [_entry(CANDIDATE_KIND_SIBLING_EPIC_SPEC, name, CANDIDATE_UNREADABLE)]
            assert f'({_orch.GATE_UNREAD_SPEC_FILE})' in row['reason']


# =============================================================================
# The per-candidate gate contract, as the documents state it
# =============================================================================
#
# Three documents restate what ``corpus cross-check`` publishes for the launch
# gate, and one further set of files states what happens to an overlapping
# candidate. Each check below reads the shipped document and compares it against
# the code or the payload, and each carries a control that removes or restores
# the thing it looks for — a check that could not fail would pin nothing.

_ORCHESTRATOR_SKILL_DOC = MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'plan-orchestrator' / 'SKILL.md'

#: The sub-headings the three contract sections sit under. A ``###`` heading does
#: not start with ``'## '``, so both stop prefixes are named.
_CROSS_CHECK_HEADING = '### corpus cross-check'
_READING_CONTRACT_HEADING = "### The gate's reading contract"
_PARALLELIZATION_HEADING = '## Parallelization by Surface Disjointness'
_CONTRACT_SECTION_STOPS = ('## ', '### ')

#: The Step 4 heading is located by its prefix, because the rest of it carries
#: typographic characters a transcribed copy would get wrong.
_STEP_4_HEADING_PREFIX = '### Step 4 '

#: The fields of the candidate's own row that Step 4 decides on.
_STEP_4_ROW_FIELDS = ('spec_comparisons', 'comparison_determinate', 'overlap_prompt_required')


def _contract_section(doc: Path, heading: str) -> str:
    """Return one heading-bounded section of ``doc`` as a single string."""
    return '\n'.join(section_lines(doc.read_text(encoding='utf-8'), heading, stop_prefixes=_CONTRACT_SECTION_STOPS))


def _step_4_section() -> str:
    """Return Step 4 of ``orchestrate.md``, located by its heading prefix."""
    text = _ORCHESTRATE_DOC.read_text(encoding='utf-8')
    headings = [line.strip() for line in text.splitlines() if line.startswith(_STEP_4_HEADING_PREFIX)]
    assert len(headings) == 1, (
        f'{len(headings)} heading(s) in {_ORCHESTRATE_DOC.name} start with {_STEP_4_HEADING_PREFIX!r} — '
        'expected exactly one'
    )
    return _contract_section(_ORCHESTRATE_DOC, headings[0])


def _undocumented_keys(keys: Any, section: str) -> list[str]:
    """Return the members of ``keys`` that ``section`` does not name, sorted.

    A key is named when it appears as a whole backticked token, with or without
    the ``[]`` suffix the documents write on a list. Matching the whole token is
    what keeps a key from being found inside a longer one: ``governing_authority``
    is not named by a section that names only ``candidate_governing_authority``.
    """
    return sorted(key for key in keys if re.search(rf'`{re.escape(key)}(?:\[\])?`', section) is None)


def _without_token(section: str, key: str) -> str:
    """Return ``section`` with every backticked occurrence of ``key`` removed."""
    return re.sub(rf'`{re.escape(key)}(?:\[\])?`', '', section)


def _cross_check_fixture_payload(plan_context) -> Any:
    """Run ``corpus cross-check`` over one own spec and one overlapping live plan."""
    _write_status(plan_context, [_row('PLAN-01')])
    _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
    _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH])
    result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)
    assert result['status'] == 'success', f'the fixture call did not succeed: {result}'
    return result


class TestStep4ReadsTheCandidatesOwnRow:
    """Step 4 of ``orchestrate.md`` decides on the candidate's own comparison row."""

    def test_step_4_names_the_row_and_the_two_fields_it_decides_on(self):
        section = _step_4_section()

        assert _undocumented_keys(_STEP_4_ROW_FIELDS, section) == [], (
            f'Step 4 of {_ORCHESTRATE_DOC.name} does not name '
            f'{_undocumented_keys(_STEP_4_ROW_FIELDS, section)} of the {len(_STEP_4_ROW_FIELDS)} row fields '
            'the admission test reads'
        )

    @pytest.mark.parametrize('field', _STEP_4_ROW_FIELDS)
    def test_a_field_removed_from_step_4_is_reported(self, field):
        # The control for the check above: the same section with one field taken
        # out must be reported as missing exactly that field.
        assert _undocumented_keys(_STEP_4_ROW_FIELDS, _without_token(_step_4_section(), field)) == [field]


class TestCrossCheckSectionDocumentsThePayload:
    """``SKILL.md`` § ``corpus cross-check`` names every key the handler returns."""

    def test_every_top_level_payload_key_is_documented(self, plan_context):
        result = _cross_check_fixture_payload(plan_context)
        section = _contract_section(_ORCHESTRATOR_SKILL_DOC, _CROSS_CHECK_HEADING)

        undocumented = _undocumented_keys(result, section)

        assert undocumented == [], (
            f'{len(undocumented)} of the {len(result)} top-level key(s) the handler returned are not named in '
            f'{_ORCHESTRATOR_SKILL_DOC.name} § {_CROSS_CHECK_HEADING!r}: {undocumented}'
        )

    def test_the_gate_keys_are_among_the_keys_the_handler_returns(self, plan_context):
        # Guards the check above against a payload that stopped carrying the gate
        # keys: it compares whatever the handler returns, so a key the handler
        # dropped would leave the documentation check green and say nothing.
        result = _cross_check_fixture_payload(plan_context)
        gate_keys = {
            'gate_population',
            'gate_excluded',
            'gate_excluded_total',
            'gate_candidate_derivation_states',
            'gate_candidates_indeterminate',
            'spec_comparisons',
            'gate_overlap_matches',
        }

        assert gate_keys <= set(result), f'the handler no longer returns {sorted(gate_keys - set(result))}'

    def test_every_row_column_of_the_two_per_candidate_lists_is_documented(self, plan_context):
        result = _cross_check_fixture_payload(plan_context)
        section = _contract_section(_ORCHESTRATOR_SKILL_DOC, _CROSS_CHECK_HEADING)
        assert result['spec_comparisons'] and result['live_plan_surfaces'], (
            'the fixture produced no spec_comparisons or live_plan_surfaces row, so no column was checked'
        )
        columns = set(result['spec_comparisons'][0]) | {'surface_source'}
        assert 'surface_source' in result['live_plan_surfaces'][0]

        undocumented = _undocumented_keys(columns, section)

        assert undocumented == [], (
            f'{len(undocumented)} of {len(columns)} row column(s) are not named in '
            f'{_ORCHESTRATOR_SKILL_DOC.name} § {_CROSS_CHECK_HEADING!r}: {undocumented}'
        )

    @pytest.mark.parametrize('key', ['gate_excluded', 'spec_comparisons', 'surface_source', 'governing_authority'])
    def test_a_key_removed_from_the_section_is_reported(self, key):
        # ``governing_authority`` is the case a substring match would miss: the
        # section still names ``candidate_governing_authority`` after the removal.
        section = _without_token(_contract_section(_ORCHESTRATOR_SKILL_DOC, _CROSS_CHECK_HEADING), key)

        assert _undocumented_keys([key], section) == [key]


class TestReadingContractNamesEveryExclusionReason:
    """The reading contract restates ``GATE_EXCLUSION_REASONS``."""

    def test_every_exclusion_reason_is_named(self):
        section = _contract_section(_ORCHESTRATION_MODEL_DOC, _READING_CONTRACT_HEADING)

        assert _undocumented_keys(GATE_EXCLUSION_REASONS, section) == [], (
            f'{_ORCHESTRATION_MODEL_DOC.name} § {_READING_CONTRACT_HEADING!r} does not name '
            f'{_undocumented_keys(GATE_EXCLUSION_REASONS, section)} of the {len(GATE_EXCLUSION_REASONS)} '
            'declared exclusion reasons'
        )

    @pytest.mark.parametrize('reason', GATE_EXCLUSION_REASONS)
    def test_a_reason_removed_from_the_section_is_reported(self, reason):
        section = _without_token(_contract_section(_ORCHESTRATION_MODEL_DOC, _READING_CONTRACT_HEADING), reason)

        assert _undocumented_keys(GATE_EXCLUSION_REASONS, section) == [reason]


# --- the superseded overlap rule ---------------------------------------------
#
# The rule that an overlapping plan is always sequenced and never emitted was
# stated at ten sites in eight files. One case per file-and-phrase pair: a site
# that stated the rule in several phrases, or a phrase stated in two files,
# yields one case each.

_SKILLS_DIR = 'marketplace/bundles/plan-marshall/skills'
_SUPERSEDED_MODEL = f'{_SKILLS_DIR}/persona-plan-orchestrator/standards/orchestration-model.md'
_SUPERSEDED_PERSONA = f'{_SKILLS_DIR}/persona-plan-orchestrator/SKILL.md'
_SUPERSEDED_ORCHESTRATE = f'{_SKILLS_DIR}/plan-orchestrator/workflow/orchestrate.md'
_SUPERSEDED_ANALYZE = f'{_SKILLS_DIR}/plan-orchestrator/workflow/analyze.md'
_SUPERSEDED_API_REFERENCE = f'{_SKILLS_DIR}/manage-config/standards/api-reference.md'
_SUPERSEDED_DATA_MODEL = f'{_SKILLS_DIR}/manage-config/standards/data-model.md'
_SUPERSEDED_MARSHAL_JSON = f'{_SKILLS_DIR}/extension-api/standards/marshal-json-reference.md'
_SUPERSEDED_CONFIG_DEFAULTS = f'{_SKILLS_DIR}/manage-config/scripts/_config_defaults.py'

_SUPERSEDED_WORDING: list[tuple[str, str]] = [
    (_SUPERSEDED_MODEL, 'surfaces do not overlap'),
    (_SUPERSEDED_MODEL, 'overlapping plans are sequenced'),
    (_SUPERSEDED_MODEL, 'colliding or unprepared plan'),
    (_SUPERSEDED_MODEL, 'emits the disjoint, prep-ready candidates'),
    (_SUPERSEDED_MODEL, 'emitting a colliding, blocked, or unprepared plan'),
    (_SUPERSEDED_MODEL, 'disjointness is necessary but not sufficient'),
    (_SUPERSEDED_MODEL, 'disjoint, prep-ready candidates'),
    (_SUPERSEDED_ORCHESTRATE, 'disjoint + prep-ready'),
    (_SUPERSEDED_ANALYZE, 'disjoint-plus-prep-ready'),
    (_SUPERSEDED_PERSONA, 'overlapping plans are sequenced'),
    (_SUPERSEDED_ORCHESTRATE, 'never emit a colliding, unresolvable, or unprepared plan'),
    (_SUPERSEDED_ORCHESTRATE, 'never emits a colliding, blocked, or unprepared plan'),
    (_SUPERSEDED_ORCHESTRATE, 'overlaps {paths} with PLAN-KK'),
    (_SUPERSEDED_ANALYZE, 'overlaps {surface} with PLAN-KK'),
    (_SUPERSEDED_API_REFERENCE, 'never emits a colliding, blocked, or unprepared plan'),
    (_SUPERSEDED_DATA_MODEL, 'never emits a colliding, blocked, or unprepared plan'),
    (_SUPERSEDED_MARSHAL_JSON, 'a colliding, blocked or unprepared candidate emits nothing'),
    (_SUPERSEDED_CONFIG_DEFAULTS, 'a colliding, blocked, or unprepared candidate emits nothing'),
]

# Guarded at import: an empty case list would collect no test and report nothing.
assert _SUPERSEDED_WORDING, 'the superseded-wording case list must not be empty'


def _flattened(text: str) -> str:
    """Lower-case ``text`` with comment markers dropped and whitespace collapsed.

    A phrase in a Python comment or a wrapped paragraph spans lines, with a
    ``#`` at the start of each continuation. Searching the raw text would miss
    it there and report the phrase absent, so the line structure is removed
    before the search.
    """
    without_markers = re.sub(r'(?m)^\s*#+\s?', '', text)
    return re.sub(r'\s+', ' ', without_markers).lower()


def _states_phrase(text: str, phrase: str) -> bool:
    """Whether ``text`` carries ``phrase``, ignoring case and line wrapping."""
    return _flattened(phrase) in _flattened(text)


def _read_repo_file(relative_path: str) -> str:
    """Read one repository file, failing when it is missing or empty.

    A file that moved or cannot be read must fail the test that looks inside
    it: "phrase not found" over a file that was never opened is not a result.
    """
    path = Path(PROJECT_ROOT) / relative_path
    assert path.is_file(), f'{relative_path} does not exist under the repository root {PROJECT_ROOT}'
    text: str = path.read_text(encoding='utf-8')
    assert text.strip(), f'{relative_path} is empty'
    return text


def _states_operator_decision(paragraph: str) -> bool:
    """Whether ``paragraph`` puts an overlap of more than one file to the operator."""
    return re.search(r'more than one file[^.]*\boperator\b', paragraph, flags=re.IGNORECASE) is not None


def _parallelization_lead_paragraph() -> str:
    """Return the lead paragraph of the parallelization section."""
    body = section_lines(
        _ORCHESTRATION_MODEL_DOC.read_text(encoding='utf-8'),
        _PARALLELIZATION_HEADING,
        stop_prefixes=_CONTRACT_SECTION_STOPS,
    )
    paragraphs = [line for line in body if line.strip()]
    assert paragraphs, f'{_ORCHESTRATION_MODEL_DOC.name} § {_PARALLELIZATION_HEADING!r} has no lead paragraph'
    return paragraphs[0]


class TestSupersededOverlapRuleIsGoneFromEverySite:
    """No site still states that an overlapping plan is always sequenced."""

    @pytest.mark.parametrize(('relative_path', 'phrase'), _SUPERSEDED_WORDING)
    def test_the_superseded_phrase_is_absent(self, relative_path, phrase):
        text = _read_repo_file(relative_path)

        assert not _states_phrase(text, phrase), f'{relative_path} still states the superseded rule: {phrase!r}'

    @pytest.mark.parametrize(('relative_path', 'phrase'), _SUPERSEDED_WORDING)
    def test_a_restored_phrase_is_detected(self, relative_path, phrase):
        # The control for the absence check: the same file with the phrase put
        # back must be reported. The phrase is restored the way the file would
        # carry it — wrapped over two comment lines in the Python file.
        text = _read_repo_file(relative_path)
        first, _, rest = phrase.partition(' ')
        restored = f'# {first}\n# {rest}\n' if relative_path.endswith('.py') else f'{phrase}\n'

        assert _states_phrase(text + '\n' + restored, phrase)

    def test_the_eight_files_the_sites_sit_in_are_all_covered(self):
        files = {relative_path for relative_path, _ in _SUPERSEDED_WORDING}

        assert len(files) == 8, f'the case list covers {len(files)} file(s), expected 8: {sorted(files)}'

    def test_the_lead_paragraph_states_the_operator_decision_for_a_multi_file_overlap(self):
        lead = _parallelization_lead_paragraph()

        assert _states_operator_decision(lead), (
            f'the lead paragraph of {_ORCHESTRATION_MODEL_DOC.name} § {_PARALLELIZATION_HEADING!r} does not '
            'state that an overlap of more than one file is put to the operator'
        )

    def test_a_lead_paragraph_without_the_operator_sentence_is_rejected(self):
        # The control: the shipped paragraph with every sentence naming the
        # operator taken out no longer satisfies the check.
        sentences = [
            sentence for sentence in _parallelization_lead_paragraph().split('. ') if 'operator' not in sentence.lower()
        ]
        assert sentences, 'removing the operator sentences left nothing to check'

        assert not _states_operator_decision('. '.join(sentences))


#: The header of the rows that carry the operator's overlap answers in a return.
_OVERLAP_PROMPTS_HEADER_RE = re.compile(r'(?m)^overlap_prompts\[P\]\{[^}\n]+\}:$')


def _overlap_prompt_headers(text: str) -> list[str]:
    """Every ``overlap_prompts[P]{...}:`` row header ``text`` carries."""
    return _OVERLAP_PROMPTS_HEADER_RE.findall(text)


class TestAnalyzeCarriesTheOverlapAnswers:
    """``analyze.md`` runs the ``next`` selection, so its return carries the overlap answers too."""

    def test_the_output_block_carries_the_same_overlap_rows_as_next(self):
        owner = _overlap_prompt_headers(_read_repo_file(_SUPERSEDED_ORCHESTRATE))
        assert len(owner) == 1, f'orchestrate.md declares {len(owner)} overlap_prompts row header(s), expected 1'

        assert _overlap_prompt_headers(_read_repo_file(_SUPERSEDED_ANALYZE)) == owner

    def test_the_log_line_names_the_overlap_answers(self):
        text = _read_repo_file(_SUPERSEDED_ANALYZE)
        messages = re.findall(r'--message "(\{analysis decision[^"]*)"', text)
        assert len(messages) == 1, f'analyze.md carries {len(messages)} Step 6 log message(s), expected 1'

        assert 'overlap answer' in messages[0]

    def test_a_document_without_the_rows_is_reported(self):
        # The control: the shipped document with the row header taken out no
        # longer carries the rows the first check looks for.
        text = _OVERLAP_PROMPTS_HEADER_RE.sub('', _read_repo_file(_SUPERSEDED_ANALYZE))

        assert _overlap_prompt_headers(text) == []


# =============================================================================
# Separate vocabularies, separate bindings
# =============================================================================


def test_the_parse_outcome_and_the_readiness_verdict_have_distinct_bindings():
    """Two independent vocabularies must not share one module-level binding.

    They coincide in spelling, so a single ``INDETERMINATE`` name would let a
    change to either silently move the other. The value equality is asserted
    alongside the binding separation so this reads as "two names, same spelling"
    rather than as an accidental divergence.
    """
    assert _orch.VERDICT_INDETERMINATE == 'indeterminate'
    assert _orch.READINESS_INDETERMINATE == 'indeterminate'
    assert not hasattr(_orch, 'INDETERMINATE'), (
        'the shadowed shared binding is back — each vocabulary owns its own name'
    )


# =============================================================================
# Single-implementation guard (population-derived)
# =============================================================================


#: The code-level signature of the verdict grammar: the distinctive key names
#: together with the separator literal. A second formatter or parser cannot be
#: written without carrying all three.
_GRAMMAR_SIGNATURE = ('checked_at', 'rescoped', VERDICT_SEPARATOR)


def _marketplace_modules() -> list:
    return sorted(MARKETPLACE_ROOT.rglob('*.py'))


def test_marketplace_module_population_is_non_empty():
    """Guards the single-implementation assertion below against a vacuous pass."""
    modules = _marketplace_modules()

    assert modules, f'no Python modules enumerated under {MARKETPLACE_ROOT}'
    assert any(module.name == 'orchestrator.py' for module in modules)


def test_only_one_module_implements_the_verdict_grammar():
    """Fails the moment a second formatter or parser of the field appears.

    Population-derived: the marketplace Python surface is enumerated at test
    time, never listed by hand — a hard-coded list would pass vacuously against
    exactly the duplicate this guard exists to catch.
    """
    carriers = [
        module
        for module in _marketplace_modules()
        if all(token in module.read_text(encoding='utf-8', errors='ignore') for token in _GRAMMAR_SIGNATURE)
    ]

    assert [module.name for module in carriers] == ['orchestrator.py'], (
        f'the re-grounding verdict grammar has a second implementation: {[str(module) for module in carriers]}'
    )


# =============================================================================
# CLI boundary (constructed argv at the subprocess boundary)
# =============================================================================


class TestCorpusCli:
    def test_should_enumerate_through_cli(self, plan_context):
        env = {'PLAN_BASE_DIR': str(plan_context.fixture_dir)}
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = run_script(SCRIPT_PATH, 'corpus', 'enumerate', '--slug', SLUG, env_overrides=env)

        assert result.returncode == 0
        assert 'status: success' in result.stdout
        assert 'rows_total: 2' in result.stdout
        assert 'rows_without_spec_count: 1' in result.stdout

    def test_should_cross_check_through_cli(self, plan_context):
        env = {'PLAN_BASE_DIR': str(plan_context.fixture_dir)}
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_live_plan(plan_context, LIVE_PLAN_ID, affected_files=[SHARED_PATH])

        result = run_script(SCRIPT_PATH, 'corpus', 'cross-check', '--slug', SLUG, env_overrides=env)

        assert result.returncode == 0
        assert 'status: success' in result.stdout
        assert 'plans_scanned: 1' in result.stdout
        assert 'file_overlap_match_count: 1' in result.stdout
        assert 'collision_detected: true' in result.stdout
        # The candidate-side tally survives the TOON serialization boundary as a
        # whole-vocabulary table — nine rows for three kinds by three states — so
        # a stated zero reaches the reader rather than being dropped in transit.
        assert 'candidate_derivation_states[9]{candidate_kind,derivation_status,count}:' in result.stdout
        assert 'candidates_indeterminate: 0' in result.stdout

    def test_should_set_and_read_a_verdict_through_cli(self, plan_context):
        env = {'PLAN_BASE_DIR': str(plan_context.fixture_dir)}
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', _ONE_CLAIM)

        stamped = run_script(
            SCRIPT_PATH,
            'corpus',
            'set-verdict',
            '--slug',
            SLUG,
            '--plan',
            'PLAN-01',
            '--claim-index',
            '0',
            '--verdict',
            'contradicted',
            '--checked-at',
            SHA,
            '--by',
            PRODUCER,
            '--rescoped',
            'no',
            '--evidence',
            'no such branch at this sha',
            env_overrides=env,
        )
        read_back = run_script(SCRIPT_PATH, 'corpus', 'verdicts', '--slug', SLUG, env_overrides=env)

        assert stamped.returncode == 0
        assert 'replaced: false' in stamped.stdout
        assert read_back.returncode == 0
        assert 'blocking_count: 1' in read_back.stdout


# =============================================================================
# corpus declaration-currency — cross-spec reconciliation read verb
# =============================================================================
#
# The cross-spec direction the single-ledger verbs cannot perform: a landed
# plan's realized footprint reconciled against OTHER staged specs' declared
# ``## Expected Surface`` paths by symmetric difference in both directions,
# with directory and recursive-glob claims resolved by containment. Every
# detector carries a matched pair — the positive-account collision cases prove
# an overlap reports, the untouched control proves disjointness stays silent —
# and the guards confirm the expected surface against the tree first per
# ADR-019 (each comparable spec asserts ``declarative`` before its comparison
# is read).

#: A real repo file beneath the ``test/plan-marshall/plan-orchestrator/``
#: directory claim — the containment input for the directory-collision case.
DIR_FOOTPRINT = 'test/plan-marshall/plan-orchestrator/test_orchestrator_corpus.py'

#: A real repo file that shares the directory claim's PREFIX but not its
#: ``/`` boundary — the negative control proving containment is not a bare
#: substring match.
DIR_PREFIX_NEAR_MISS = 'test/plan-marshall/plan-orchestrator-extra.py'


def _currency(plan_context, footprint_csv: str, **overrides: Any) -> Any:
    """Run the declaration-currency verb against the fixture epic.

    Returns ``Any`` for the same ``load_script_module`` reason ``_surfaces``
    states. ``footprint_csv`` is the landed realized footprint the caller
    resolved upstream; the verb compares it, it never resolves it.
    """
    return cmd_corpus_declaration_currency(_variant(_CURRENCY_ARGS, footprint_paths=footprint_csv, **overrides))


def _crow_for(result: Any, spec_name: str) -> Any:
    """The single ``specs[]`` row for one spec, asserting it is single."""
    match = [row for row in result['specs'] if row['spec'] == spec_name]
    assert len(match) == 1, f'{spec_name} contributed {len(match)} rows, expected exactly 1'
    return match[0]


class TestDeclarationCurrencyUntouchedClean:
    """The matched untouched control: disjointness reports clean, never a collision."""

    def test_an_untouched_spec_reports_clean(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(OTHER_PATH))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_surface(SHARED_PATH))

        result = _currency(plan_context, DIR_FOOTPRINT)

        assert result['status'] == 'success'
        assert result['collision_detected'] is False
        assert result['collision_count'] == 0
        assert result['collisions'] == []
        assert sorted(result['checked_and_clean']) == ['PLAN-01-alpha.md', 'PLAN-02-beta.md']
        assert result['could_not_check'] == []

    def test_the_clean_control_first_confirms_the_surface_against_the_tree(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(OTHER_PATH))

        result = _currency(plan_context, DIR_FOOTPRINT)

        row = _crow_for(result, 'PLAN-01-alpha.md')
        assert row['derivation_status'] == SURFACE_DECLARATIVE
        assert row['admits_check'] is True


class TestDeclarationCurrencyFileCollision:
    """Positive-account file collision: an overlapping footprint reports without a manual sweep."""

    def test_a_landed_footprint_overlapping_another_spec_reports(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_surface(OTHER_PATH))

        result = _currency(plan_context, SHARED_PATH)

        assert result['collision_detected'] is True
        assert result['collision_count'] == 1
        assert [hit['spec'] for hit in result['collisions']] == ['PLAN-01-alpha.md']
        assert result['collisions'][0]['overlapping_files'] == [SHARED_PATH]
        assert result['checked_and_clean'] == ['PLAN-02-beta.md']

    def test_the_colliding_row_publishes_both_difference_directions(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_surface(OTHER_PATH))

        result = _currency(plan_context, SHARED_PATH)

        hit = _crow_for(result, 'PLAN-01-alpha.md')
        assert hit['footprint_count'] == 1
        assert hit['spec_claimed_count'] == 1
        assert hit['footprint_not_spec'] == []
        assert hit['spec_not_footprint'] == []
        assert hit['symmetric_difference_count'] == 0
        assert hit['state'] == CURRENCY_AGREE
        assert hit['collision'] is True
        miss = _crow_for(result, 'PLAN-02-beta.md')
        assert miss['footprint_not_spec'] == [SHARED_PATH]
        assert miss['spec_not_footprint'] == [OTHER_PATH]
        assert miss['symmetric_difference_count'] == 2
        assert miss['state'] == CURRENCY_DISAGREE
        assert miss['collision'] is False


class TestDeclarationCurrencyDirectoryCollision:
    """A directory-claiming spec is evaluated by containment, never dropped to silence."""

    def test_a_file_beneath_a_directory_claim_collides(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            surface_lines=['- Adds `test/plan-marshall/plan-orchestrator/`'],
        )

        result = _currency(plan_context, DIR_FOOTPRINT)

        assert result['collision_detected'] is True
        row = _crow_for(result, 'PLAN-01-alpha.md')
        assert row['derivation_status'] == SURFACE_DECLARATIVE
        assert row['collision'] is True
        assert row['overlapping_files'] == [DIR_FOOTPRINT]

    def test_containment_requires_the_slash_boundary(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(
            plan_context,
            'PLAN-01-alpha.md',
            surface_lines=['- Adds `test/plan-marshall/plan-orchestrator/`'],
        )

        result = _currency(plan_context, DIR_PREFIX_NEAR_MISS)

        assert result['collision_detected'] is False
        row = _crow_for(result, 'PLAN-01-alpha.md')
        assert row['collision'] is False
        assert result['checked_and_clean'] == ['PLAN-01-alpha.md']


class TestDeclarationCurrencyUnevaluated:
    """A spec whose surface cannot be evaluated reports unevaluated, never disjoint."""

    def test_a_spec_with_no_surface_section_is_unevaluated_not_clean(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec_without_surface_section(plan_context, 'PLAN-01-alpha.md')
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_surface(OTHER_PATH))

        result = _currency(plan_context, SHARED_PATH)

        row = _crow_for(result, 'PLAN-01-alpha.md')
        assert row['state'] == CURRENCY_UNEVALUATED
        assert row['admits_check'] is False
        assert result['could_not_check'] == ['PLAN-01-alpha.md']
        assert 'PLAN-01-alpha.md' not in result['checked_and_clean']
        assert result['collision_detected'] is False

    def test_an_absent_surface_reports_absent_not_unreadable(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec_without_surface_section(plan_context, 'PLAN-01-alpha.md')

        result = _currency(plan_context, SHARED_PATH)

        row = _crow_for(result, 'PLAN-01-alpha.md')
        assert row['state'] == CURRENCY_UNEVALUATED
        assert row['derivation_status'] == SURFACE_ABSENT

    def test_the_state_tally_spans_the_whole_vocabulary(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec_without_surface_section(plan_context, 'PLAN-01-alpha.md')

        result = _currency(plan_context, SHARED_PATH)

        tallied = [row['state'] for row in result['state_tally']]
        assert tallied == list(CURRENCY_STATES)
        assert result['specs_unevaluated'] == 1
        assert result['specs_compared'] == 0


class TestDeclarationCurrencySymmetricDifference:
    """Equal-size disjoint sets disagree — the verdict never rests on cardinality."""

    def test_two_singletons_sharing_no_member_disagree(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(OTHER_PATH))

        result = _currency(plan_context, SHARED_PATH)

        row = _crow_for(result, 'PLAN-01-alpha.md')
        assert row['footprint_not_spec_count'] == 1
        assert row['spec_not_footprint_count'] == 1
        assert row['symmetric_difference_count'] == 2
        assert row['state'] == CURRENCY_DISAGREE

    def test_an_empty_footprint_does_not_turn_prose_into_vacuous(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=list(_DEFAULT_SURFACE))

        result = _currency(plan_context, '')

        row = _crow_for(result, 'PLAN-01-alpha.md')
        assert row['state'] == CURRENCY_UNEVALUATED


class TestDeclarationCurrencyBaseAnchorAndScope:
    def test_the_footprint_base_anchor_rides_with_the_counts(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = _currency(plan_context, SHARED_PATH)

        assert result['footprint_count'] == 1
        assert result['footprint_paths'] == [SHARED_PATH]
        assert result['footprint_base_ref'] == 'origin/main'
        assert result['footprint_base_kind'] == 'remote-tracking'
        assert isinstance(result['footprint_base_sha'], str)

    def test_the_landed_plans_own_spec_is_excluded(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_surface(OTHER_PATH))

        result = _currency(plan_context, SHARED_PATH, exclude_spec='PLAN-01-alpha.md')

        assert result['specs_total'] == 2
        assert result['specs_excluded'] == 1
        assert result['specs_scanned'] == 1
        assert [row['spec'] for row in result['specs']] == ['PLAN-02-beta.md']
        assert result['collision_detected'] is False

    def test_a_non_matching_exclude_spec_reports_zero_excluded(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = _currency(plan_context, SHARED_PATH, exclude_spec='PLAN-99-missing.md')

        assert result['specs_total'] == 1
        assert result['specs_excluded'] == 0
        assert result['specs_scanned'] == 1

    def test_an_option_like_base_ref_reports_an_error_never_a_sha(self):
        result = _orch._resolve_footprint_base('--help')

        assert result['footprint_base_sha'] == ''
        assert 'footprint_base_error' in result

    def test_a_revision_range_never_reports_a_sha(self):
        result = _orch._resolve_footprint_base('HEAD..HEAD')

        assert result['footprint_base_sha'] == ''
        assert 'footprint_base_error' in result

    def test_the_payload_names_its_governing_authority(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = _currency(plan_context, SHARED_PATH)

        assert 'ADR-019' in result['governing_authority']


class TestDeclarationCurrencyRefusals:
    def test_an_unsafe_slug_is_refused(self):
        result = cmd_corpus_declaration_currency(_variant(_CURRENCY_ARGS, slug='../escape'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_slug'

    def test_an_epic_with_no_store_tree_is_refused(self, plan_context):
        result = cmd_corpus_declaration_currency(_variant(_CURRENCY_ARGS, slug='no-such-epic'))

        assert result['status'] == 'error'
        assert result['error'] == 'not_found'


class TestDeclarationCurrencyReadOnlyBoundary:
    def test_declaration_currency_leaves_the_tree_byte_identical(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))
        root = _epic_dir(plan_context)
        before = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert before, 'fixture tree did not materialize'

        result = _currency(plan_context, SHARED_PATH)

        after = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert after == before
        assert result['collision_count'] == 1, (
            'the read-only claim must be proven on a scan that actually COLLIDED '
            '— a scan finding nothing would leave the tree untouched vacuously'
        )

    def test_declaration_currency_runs_through_cli(self, plan_context):
        env = {'PLAN_BASE_DIR': str(plan_context.fixture_dir)}
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_surface(SHARED_PATH))

        result = run_script(
            SCRIPT_PATH,
            'corpus',
            'declaration-currency',
            '--slug',
            SLUG,
            '--footprint-paths',
            SHARED_PATH,
            env_overrides=env,
        )

        assert result.returncode == 0
        assert 'status: success' in result.stdout
        assert 'collision_detected: true' in result.stdout


# =============================================================================
# corpus lint-done-whens — the two Done-when authoring contradictions
# =============================================================================
#
# The template and `decompose.md` Step 4 state the rules; this verb is the script
# that applies them. Both rules are string facts over one spec's own text, so
# neither is left to a reader's judgement at cleanup. Every detector carries a
# matched negative: a Done-when that says "fails at" WITHOUT a preservation word,
# and one that says "holds at" over a symbol no HYPOTHESIS claim names.

cmd_corpus_lint_done_whens = _orch.cmd_corpus_lint_done_whens
DONE_WHEN_RULE_FAILS_AT = _orch.DONE_WHEN_RULE_FAILS_AT
DONE_WHEN_RULE_HOLDS_AT = _orch.DONE_WHEN_RULE_HOLDS_AT
DONE_WHEN_RULES = _orch.DONE_WHEN_RULES

_LINT_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'corpus',
    'lint-done-whens',
    '--slug',
    SLUG,
    register=False,
)

_CLEANUP_DOC = MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'plan-orchestrator' / 'workflow' / 'cleanup.md'

#: A claim naming the symbol the "holds at" control rests on.
_HYPOTHESIS_CLAIM = '- HYPOTHESIS: the reader parses `fence_marker` today — confirm at `fence_marker`'


def _lint_spec(plan_context, *, done_when: str, claims: list | None = None, name: str = 'PLAN-01-alpha.md') -> Path:
    """Write one staged spec carrying a Done-when paragraph and the supplied claims."""
    lines = [
        '# PLAN-01: Fixture',
        '',
        '## Deliverables',
        '',
        '1. **A deliverable.**',
        f'   *Done when:* {done_when}',
        '',
        '## Claim Labels',
        '',
        *(claims if claims is not None else [_DEFAULT_CLAIM]),
        '',
        '## Expected Surface',
        '',
        *_DEFAULT_SURFACE,
    ]
    path = _epic_dir(plan_context) / 'plans' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return path


def _lint_rules(result: Any) -> set:
    return {finding['rule'] for finding in result['findings']}


class TestLintDoneWhens:
    def test_a_fails_at_beside_a_preservation_word_is_reported(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(plan_context, done_when='the parser fails at `abc1234` while the old path still holds.')

        result = cmd_corpus_lint_done_whens(_LINT_ARGS)

        assert _lint_rules(result) == {DONE_WHEN_RULE_FAILS_AT}
        assert result['specs_with_done_when'] == 1
        assert result['rule_counts'] == [
            {'rule': DONE_WHEN_RULE_FAILS_AT, 'count': 1},
            {'rule': DONE_WHEN_RULE_HOLDS_AT, 'count': 0},
        ]

    @pytest.mark.parametrize('word', ['still', 'keeps', 'unchanged'])
    def test_each_preservation_word_fires_the_rule(self, plan_context, word):
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(plan_context, done_when=f'the parser fails at `abc1234` and it {word} the old behaviour.')

        assert _lint_rules(cmd_corpus_lint_done_whens(_LINT_ARGS)) == {DONE_WHEN_RULE_FAILS_AT}

    def test_a_fails_at_without_a_preservation_word_is_silent(self, plan_context):
        # The matched negative: the same clause shape, no claim that the
        # behaviour already holds.
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(plan_context, done_when='the parser fails at `abc1234` today.')

        result = cmd_corpus_lint_done_whens(_LINT_ARGS)

        assert result['findings'] == []
        assert result['findings_count'] == 0

    def test_a_quoted_rule_vocabulary_is_not_read_as_the_defect(self, plan_context):
        """A spec DESCRIBING the rule quotes its words; a quoted word is named, not asserted."""
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(
            plan_context,
            done_when='a Done-when that carries a "fails at" clause beside "still" or "keeps" is flagged.',
        )

        assert cmd_corpus_lint_done_whens(_LINT_ARGS)['findings'] == []

    def test_a_single_quoted_rule_vocabulary_is_not_read_as_the_defect(self, plan_context):
        # Single quotes are NOT stripped: an ordinary contraction would pair with
        # them and swallow the clause. A spec quoting the rule in single quotes is
        # reported, which is the safe direction — a triaged false positive beats a
        # silently missed defect.
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(plan_context, done_when="a rule naming a 'fails at' clause beside 'still' is flagged.")

        assert _lint_rules(cmd_corpus_lint_done_whens(_LINT_ARGS)) == {DONE_WHEN_RULE_FAILS_AT}

    def test_an_apostrophe_in_a_contraction_does_not_swallow_the_clause(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(
            plan_context,
            done_when="the parser's reader fails at `abc1234` while it's still broken.",
        )

        assert _lint_rules(cmd_corpus_lint_done_whens(_LINT_ARGS)) == {DONE_WHEN_RULE_FAILS_AT}

    def test_a_done_when_inside_a_fenced_example_is_not_read(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        body = (
            '# PLAN-01\n\n## Deliverables\n\n1. **A deliverable.**\n\n'
            '   ```text\n'
            '   *Done when:* the parser fails at `abc1234` while it still holds.\n'
            '   ```\n'
        )
        path = _epic_dir(plan_context) / 'plans' / 'PLAN-01-alpha.md'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8')

        result = cmd_corpus_lint_done_whens(_LINT_ARGS)

        assert result['specs_with_done_when'] == 0
        assert result['findings'] == []

    def test_a_hyphenated_compound_is_not_a_preservation_claim(self, plan_context):
        # ``statement-keeps-default`` names a rule; the hyphenated compound never
        # asserts that a behaviour still holds.
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(plan_context, done_when='a doc test asserts the statement-keeps-`default` rule and fails at HEAD.')

        assert cmd_corpus_lint_done_whens(_LINT_ARGS)['findings'] == []

    def test_a_holds_at_over_a_hypothesis_symbol_is_reported(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(
            plan_context,
            done_when='the existing form holds at `abc1234` over `fence_marker`.',
            claims=[_HYPOTHESIS_CLAIM],
        )

        result = cmd_corpus_lint_done_whens(_LINT_ARGS)

        assert _lint_rules(result) == {DONE_WHEN_RULE_HOLDS_AT}
        assert result['findings'][0]['symbol'] == 'fence_marker'

    def test_a_holds_at_over_a_settled_symbol_is_silent(self, plan_context):
        # The matched negative: the symbol is named by an OBSERVED claim, not a
        # HYPOTHESIS one, so the Done-when rests on nothing unsettled.
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(
            plan_context,
            done_when='the existing form holds at `abc1234` over `fence_marker`.',
            claims=['- OBSERVED: the reader parses `fence_marker` — read at `x.py` § `f`'],
        )

        assert cmd_corpus_lint_done_whens(_LINT_ARGS)['findings'] == []

    def test_a_settled_hypothesis_claim_is_not_flagged(self, plan_context):
        """A claim carrying a `corroborated` verdict is settled, label notwithstanding."""
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(
            plan_context,
            done_when='the existing form holds at `abc1234` over `fence_marker`.',
            claims=[_HYPOTHESIS_CLAIM],
        )
        assert _lint_rules(cmd_corpus_lint_done_whens(_LINT_ARGS)) == {DONE_WHEN_RULE_HOLDS_AT}

        stamped = cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0))
        result = cmd_corpus_lint_done_whens(_LINT_ARGS)

        assert stamped['status'] == 'success'
        assert result['findings'] == [], 'a settled claim is no longer the unsettled premise the rule names'

    def test_a_contradicted_hypothesis_claim_is_still_flagged(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(
            plan_context,
            done_when='the existing form holds at `abc1234` over `fence_marker`.',
            claims=[_HYPOTHESIS_CLAIM],
        )
        cmd_corpus_set_verdict(_set_verdict_args('PLAN-01', 0, verdict='contradicted', rescoped='no'))

        assert _lint_rules(cmd_corpus_lint_done_whens(_LINT_ARGS)) == {DONE_WHEN_RULE_HOLDS_AT}

    def test_a_hypothesis_symbol_on_a_continuation_line_is_still_read(self, plan_context):
        """The claim's symbol may wrap; the whole claim block is scanned."""
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(
            plan_context,
            done_when='the existing form holds at `abc1234` over `fence_marker`.',
            claims=[
                '- HYPOTHESIS: the shared fence reader is owned by',
                '  `fence_marker` today — confirm at outline',
            ],
        )

        assert _lint_rules(cmd_corpus_lint_done_whens(_LINT_ARGS)) == {DONE_WHEN_RULE_HOLDS_AT}

    def test_a_spec_with_no_done_when_contributes_no_row(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01-alpha.md')

        result = cmd_corpus_lint_done_whens(_LINT_ARGS)

        assert result['specs_total'] == 1
        assert result['specs_with_done_when'] == 0
        assert result['findings'] == []

    def test_an_unreadable_spec_is_named_rather_than_skipped(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02')])
        _lint_spec(plan_context, done_when='the parser fails at `abc1234` while it still holds.')
        broken = _epic_dir(plan_context) / 'plans' / 'PLAN-02-broken.md'
        broken.write_bytes(_UNDECODABLE)

        result = cmd_corpus_lint_done_whens(_LINT_ARGS)

        assert result['specs_total'] == 2
        assert result['specs_scanned'] == 1
        assert result['unreadable_count'] == 1
        assert result['unreadable'][0]['spec'] == 'PLAN-02-broken.md'

    def test_an_unsafe_slug_is_refused(self):
        result = cmd_corpus_lint_done_whens(_variant(_LINT_ARGS, slug='../escape'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_slug'

    def test_an_epic_with_no_store_tree_is_refused(self, plan_context):
        result = cmd_corpus_lint_done_whens(_variant(_LINT_ARGS, slug='no-such-epic'))

        assert result['status'] == 'error'
        assert result['error'] == 'not_found'

    def test_the_verb_leaves_the_tree_byte_identical(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _lint_spec(plan_context, done_when='the parser fails at `abc1234` while it still holds.')
        root = _epic_dir(plan_context)
        before = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert before, 'fixture tree did not materialize'

        result = cmd_corpus_lint_done_whens(_LINT_ARGS)

        after = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert after == before
        assert result['findings_count'] == 1, (
            'the read-only claim must be proven on a scan that actually HIT — a scan finding '
            'nothing would leave the tree untouched vacuously'
        )


class TestCleanupConsumesTheLint:
    """``cleanup`` Step 5 runs the verb and names both rules it reports."""

    def _step_five(self) -> str:
        body = section_lines(_CLEANUP_DOC.read_text(encoding='utf-8'), '### Step 5 (A3): Ambiguity')
        return '\n'.join(body)

    def test_step_five_names_the_verb_and_both_rules(self):
        step = self._step_five()

        assert 'corpus lint-done-whens' in step
        for rule in DONE_WHEN_RULES:
            assert f'`{rule}`' in step, rule


# =============================================================================
# corpus spec-skills — the declaration, its suggested fill, and the emit verdict
# =============================================================================
#
# The verb is the orchestrator half of the per-deliverable declaration: it reads
# the lines through the SAME shared reader the runbook lane loads, maps the
# declared surface to the project's CONFIGURED domains (file type first, then the
# module's applicable domains), and reports each domain's configured implementation
# skills. Its `emit_allowed` is the gate `next` refuses on. The fixtures name REAL
# repository paths, because the module mapping is a read of this repository's
# architecture data rather than a stub.

cmd_corpus_spec_skills = _orch.cmd_corpus_spec_skills

_SPEC_SKILLS_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'corpus',
    'spec-skills',
    '--slug',
    SLUG,
    '--plan',
    'PLAN-01',
    register=False,
)

#: A source path owned by a Python-domain module.
_PYTHON_SURFACE = 'marketplace/bundles/pm-dev-python/skills/plan-marshall-plugin/extension.py'


def _write_skills_spec(
    plan_context,
    surface_lines: list,
    *,
    skills: str = '',
    persona: str = '',
    name: str = 'PLAN-01-alpha.md',
) -> Path:
    """Write a staged spec carrying a declaration and the supplied surface."""
    lines = [
        '# PLAN-01: Fixture',
        '',
        '## Deliverables',
        '',
        '1. **A deliverable.**',
        '   *Done when:* it holds at `abc1234`.',
    ]
    if skills:
        lines.append(f'   - Skills: {skills}')
    if persona:
        lines.append(f'   - Persona: {persona}')
    lines += ['', '## Expected Surface', '', *surface_lines]
    path = _epic_dir(plan_context) / 'plans' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return path


class TestCorpusSpecSkills:
    def test_a_python_spec_yields_the_python_domain_skills(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_skills_spec(
            plan_context,
            [f'- OBSERVED: `{_PYTHON_SURFACE}`'],
            skills='plan-marshall:ref-toon-format',
            persona='implementer',
        )

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        assert result['status'] == 'success'
        assert result['configured_domains_total'] >= 1, 'the project configuration was not read'
        assert result['configured_domains_readable'] is True
        assert result['suggestion_scope'] == 'spec'
        row = result['paths'][0]
        assert row['path'] == _PYTHON_SURFACE
        assert row['module'] == 'pm-dev-python'
        assert row['domain'] == 'python', 'the path file type did not place it in the python domain'
        assert row['domain_source'] == 'file_glob'
        assert row['mapped'] is True
        assert row['kind'] == 'source'
        assert row['skills'] == ['pm-dev-python:python-core', 'plan-marshall:ref-code-quality'], (
            f"the python domain's configured implementation defaults were not returned: {row['skills']}"
        )
        assert result['suggested_skills'] == sorted(row['skills'])
        assert result['suggested_persona'] == 'implementer'
        assert result['skill_source'] == (
            'skill_domains.{domain}.core+implementation.defaults, excluded_skills applied (project configuration)'
        )
        assert result['emit_allowed'] is True
        assert result['declaration'] == 'declared'

    def test_a_java_path_yields_the_java_domain_skills_when_the_project_configures_one(self, plan_context, monkeypatch):
        """The Maven/Java arm, over a project that configures a java domain.

        This repository configures NO java domain and holds no Maven module, so the
        live configuration cannot exhibit it. The fixture supplies the java domain
        through the same seam the production read uses, and the mapping under test
        is the real one: a ``.java`` path resolves to the java domain and its
        configured implementation defaults are returned verbatim.
        """
        _write_status(plan_context, [_row('PLAN-01')])
        java_surface = 'test/plan-marshall/plan-orchestrator/Sample.java'
        _write_skills_spec(plan_context, [f'- OBSERVED: `{java_surface}`'], persona='implementer')
        java_domain = {
            'domain': 'java',
            'globs': ['**/*.java'],
            'config': {
                'implementation': {
                    'defaults': [
                        {'skill': 'pm-dev-java:java-core', 'description': 'Core Java standards'},
                        {'skill': 'pm-dev-java:javadoc', 'description': 'JavaDoc standards'},
                    ]
                }
            },
        }
        monkeypatch.setattr(_orch, '_configured_domains', lambda: ([java_domain], True, []))

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        row = result['paths'][0]
        assert row['domain'] == 'java'
        assert row['domain_source'] == 'file_glob'
        assert row['skills'] == ['pm-dev-java:java-core', 'pm-dev-java:javadoc']

    def test_a_path_no_file_glob_places_falls_back_to_the_modules_domain(self, plan_context):
        """The SECOND rung, live: a .java path in this repository.

        This project configures no java domain and holds no Maven module, so the file
        type places nothing. The path's module (plan-marshall) reports a configured
        applicable domain, and that domain's skills are returned — the fallback rung
        exercised against the real repository data, not a stub.
        """
        _write_status(plan_context, [_row('PLAN-01')])
        _write_skills_spec(plan_context, ['- OBSERVED: `test/plan-marshall/plan-orchestrator/Sample.java`'])

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        row = result['paths'][0]
        assert row['domain_source'] == 'module_domain'
        assert row['module'] == 'plan-marshall'
        assert row['domain'] == 'plan-marshall-plugin-dev'
        assert row['mapped'] is True

    def test_the_suggestion_takes_core_and_implementation_after_the_project_veto(self):
        """The veto is the project's, applied through the one shared filter."""
        domain = {
            'domain': 'java',
            'globs': [],
            'config': {
                'bundle': 'pm-dev-java',
                'excluded_skills': ['pm-dev-java:javadoc', 'lombok'],
                'core': {'defaults': [{'skill': 'pm-dev-java:java-core', 'description': ''}]},
                'implementation': {
                    'defaults': [
                        {'skill': 'pm-dev-java:java-core', 'description': ''},
                        {'skill': 'pm-dev-java:javadoc', 'description': ''},
                        {'skill': 'pm-dev-java:lombok', 'description': ''},
                    ]
                },
            },
        }

        assert _orch._suggested_skills(domain) == ['pm-dev-java:java-core']

    def test_an_unmapped_path_is_reported_never_guessed(self, plan_context):
        # A bare filename is not a resolvable repo path: the surface reader reports
        # it unresolved, and the verb surfaces it as unmapped rather than mapping
        # it against a sibling the author never wrote.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_skills_spec(plan_context, [f'- OBSERVED: `{_PYTHON_SURFACE}` and `b.py`'])

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        assert result['unmapped'] == ['b.py']
        assert result['unmapped_count'] == 1
        assert any(row['path'] == 'b.py' and row['mapped'] is False for row in result['paths'])

    def test_an_unreadable_configuration_is_not_a_zero_domain_count(self, plan_context, monkeypatch):
        # A failed configuration read must not read as "the project configures no
        # domains": every path would be unmapped and the author told to record
        # `none`. The payload names the failed read instead.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_skills_spec(plan_context, [f'- OBSERVED: `{_PYTHON_SURFACE}`'])
        monkeypatch.setattr(_orch, '_configured_domains', lambda: ([], False, []))

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        assert result['configured_domains_readable'] is False
        assert result['suggestion_unavailable'] == 'project_configuration_unreadable'
        assert result['paths'][0]['mapped'] is False
        assert 'configuration' in result['paths'][0]['reason']

    def test_an_unreadable_spec_is_refused_rather_than_passed_as_undeclared(self, plan_context):
        # A failed read must never resolve to "declares nothing": that would pass the
        # emission gate over a spec nobody read.
        _write_status(plan_context, [_row('PLAN-01')])
        path = _epic_dir(plan_context) / 'plans' / 'PLAN-01-alpha.md'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'\xff\xfe not valid utf-8 \xff')

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        assert result['status'] == 'error'
        assert result['error'] == 'unreadable'

    def test_a_declared_skill_that_does_not_exist_refuses_the_emission(self, plan_context):
        """The `next` fixture: a spec naming a skill the bundles do not ship."""
        _write_status(plan_context, [_row('PLAN-01')])
        _write_skills_spec(plan_context, [f'- OBSERVED: `{_PYTHON_SURFACE}`'], skills='plan-marshall:does-not-exist')

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        assert result['emit_allowed'] is False
        assert result['missing_skills'] == ['plan-marshall:does-not-exist']
        assert result['missing_probed'], 'a missing skill must name the paths that were probed'

    def test_skills_none_declares_an_answered_absence_and_still_emits(self, plan_context):
        # The template's `Skills: none` states that the project configures no domain
        # skills; it is a declaration (the author looked), never a skill named `none`
        # to probe — and never the same reading as a deliverable with no line at all.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_skills_spec(plan_context, [f'- OBSERVED: `{_PYTHON_SURFACE}`'], skills='none')

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        assert result['declaration'] == 'declared', 'a Skills line is present, so the spec declared'
        assert result['missing_skills'] == []
        assert result['emit_allowed'] is True
        assert result['deliverables'][0]['declared_skills'] == []

    def test_a_spec_declaring_nothing_still_emits(self, plan_context):
        # The preserved half: the lines are optional, so an undeclared spec still
        # reaches the queue and the lane resolves `none named`.
        _write_status(plan_context, [_row('PLAN-01')])
        _write_skills_spec(plan_context, [f'- OBSERVED: `{_PYTHON_SURFACE}`'])

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        assert result['declaration'] == 'none named'
        assert result['missing_skills'] == []
        assert result['emit_allowed'] is True

    def test_a_resolvable_persona_kind_resolves_and_a_missing_one_does_not(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_skills_spec(plan_context, [f'- OBSERVED: `{_PYTHON_SURFACE}`'], persona='implementer')
        resolved = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        _write_skills_spec(plan_context, [f'- OBSERVED: `{_PYTHON_SURFACE}`'], persona='astronaut')
        missing = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        assert resolved['emit_allowed'] is True
        assert missing['emit_allowed'] is False
        assert missing['missing_skills'] == ['persona-astronaut']

    def test_the_surface_is_read_through_the_single_reader(self, plan_context):
        # A spec with no `## Expected Surface` at all: the verb reports the
        # reader's own state and suggests nothing, rather than inventing a surface.
        _write_status(plan_context, [_row('PLAN-01')])
        path = _epic_dir(plan_context) / 'plans' / 'PLAN-01-alpha.md'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('# PLAN-01\n\n## Deliverables\n\n1. **A deliverable.**\n', encoding='utf-8')

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        assert result['surface_derivation_status'] == SURFACE_ABSENT
        assert result['surface_paths_total'] == 0
        assert result['suggested_skills'] == []
        assert result['emit_allowed'] is True

    def test_an_unsafe_slug_is_refused(self):
        result = cmd_corpus_spec_skills(_variant(_SPEC_SKILLS_ARGS, slug='../escape'))

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_slug'

    def test_an_absent_spec_is_refused_with_the_available_specs(self, plan_context):
        _write_status(plan_context, [_row('PLAN-09')])

        result = cmd_corpus_spec_skills(_variant(_SPEC_SKILLS_ARGS, plan='PLAN-77'))

        assert result['status'] == 'error'
        assert result['error'] == 'spec_not_found'
        assert 'available_specs' in result

    def test_the_verb_leaves_the_tree_byte_identical(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_skills_spec(plan_context, [f'- OBSERVED: `{_PYTHON_SURFACE}`'], skills='plan-marshall:ref-toon-format')
        root = _epic_dir(plan_context)
        before = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert before, 'fixture tree did not materialize'

        result = cmd_corpus_spec_skills(_SPEC_SKILLS_ARGS)

        after = {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}
        assert after == before
        assert result['surface_paths_total'] == 1, (
            'the read-only claim must be proven on a read that actually RESOLVED a path'
        )


class TestNextConsumesTheDeclarationGate:
    """Step 4 of ``orchestrate.md`` refuses a candidate whose declaration is missing."""

    def test_step_four_names_the_emit_verdict_as_a_conjunct(self):
        step = _step_4_section()

        assert 'corpus spec-skills' in step
        assert 'emit_allowed' in step
        assert 'missing_skills' in step

    def test_cleanup_step_five_flags_a_spec_with_no_declaration(self):
        body = section_lines(_CLEANUP_DOC.read_text(encoding='utf-8'), '### Step 5 (A3): Ambiguity')
        step = '\n'.join(body)

        assert 'corpus spec-skills' in step
        assert 'none named' in step


# =============================================================================
# corpus dependencies — the fourth admission test
# =============================================================================


def _write_spec_body(plan_context, name: str, body: str) -> Path:
    path = _epic_dir(plan_context) / 'plans' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding='utf-8')
    return path


def _dependency_spec(depends_on: str, deliverables: str = '1. first') -> str:
    return (
        '# PLAN-NN: Fixture\n\n'
        '## Deliverables\n\n'
        f'{deliverables}\n\n'
        '## Expected Surface\n\n'
        '- OBSERVED: `marketplace/bundles/demo/SKILL.md`\n\n'
        '## Dependencies and Sequencing\n\n'
        f'- Depends on: {depends_on}\n'
    )


_DEPENDENCIES_ARGS = parse_ns(
    _ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'corpus', 'dependencies', '--slug', SLUG, register=False
)


def _dependency_row(result: dict, spec_name: str) -> dict:
    found: dict = next(row for row in result['specs'] if row['spec'] == spec_name)
    return found


class TestCorpusDependencies:
    """The dependency read fails closed and names the plan that blocks."""

    def test_a_dependency_on_a_staged_plan_blocks_and_names_it(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='staged')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('PLAN-02'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['admission'] == _orch.DEPENDENCY_BLOCKED
        assert 'PLAN-02' in row['reason']
        assert 'staged' in row['reason']
        assert row['dependencies'][0]['state'] == 'staged'

    def test_a_dependency_shipped_live_admits(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='shipped')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('PLAN-02'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['admission'] == _orch.DEPENDENCY_ADMITTED
        assert row['reason'] == ''

    def test_a_dependency_landed_admits(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='landed')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('PLAN-02'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        assert _dependency_row(result, 'PLAN-01-own.md')['admission'] == _orch.DEPENDENCY_ADMITTED

    def test_an_archived_shipped_dependency_admits(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        archive_dir = _epic_dir(plan_context) / 'queue' / 'archive'
        archive_dir.mkdir(parents=True, exist_ok=True)
        (archive_dir / 'PLAN-09.json').write_text(
            json.dumps({**_row('PLAN-09', status='shipped'), 'seq': 9}), encoding='utf-8'
        )
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('PLAN-09'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['admission'] == _orch.DEPENDENCY_ADMITTED
        assert row['dependencies'][0]['row_source'] == 'archived'

    def test_a_dependency_with_no_row_is_indeterminate(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('PLAN-77'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['admission'] == _orch.DEPENDENCY_INDETERMINATE
        assert 'PLAN-77' in row['reason']
        assert row['dependencies'][0]['state'] == _orch.DEPENDENCY_STATE_NO_ROW

    def test_an_unreadable_declaration_is_indeterminate(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('version two please'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['dependency_status'] == _orch.DEPENDENCY_UNREADABLE
        assert row['admission'] == _orch.DEPENDENCY_INDETERMINATE

    def test_none_admits(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('none'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        assert _dependency_row(result, 'PLAN-01-own.md')['admission'] == _orch.DEPENDENCY_ADMITTED

    def test_a_declaration_under_another_heading_is_not_admitted(self, plan_context):
        # A `Depends on` line under `## Dependencies` must never read as absent:
        # it would admit a spec whose dependency (PLAN-LB-001) has not shipped.
        # The dependency is staged, so a parsed read would BLOCK rather than read
        # absent — which distinguishes this from the unreadable-indeterminate arm.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-LB-001', status='staged')])
        body = (
            '# PLAN-01: Fixture\n\n'
            '## Deliverables\n\n1. first\n\n'
            '## Expected Surface\n\n- OBSERVED: `marketplace/bundles/demo/SKILL.md`\n\n'
            '## Dependencies\n\n- Depends on: PLAN-LB-001\n'
        )
        _write_spec_body(plan_context, 'PLAN-01-own.md', body)

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['dependency_status'] in ('parsed', 'unreadable')
        assert row['admission'] == _orch.DEPENDENCY_INDETERMINATE

    def test_a_spec_with_no_dependency_declaration_admits(self, plan_context):
        # The fail-closed read must not turn a spec that declares nothing into an
        # indeterminate one: no `Depends on` text anywhere still reads absent.
        _write_status(plan_context, [_row('PLAN-01')])
        body = (
            '# PLAN-01: Fixture\n\n'
            '## Deliverables\n\n1. first\n\n'
            '## Expected Surface\n\n- OBSERVED: `marketplace/bundles/demo/SKILL.md`\n'
        )
        _write_spec_body(plan_context, 'PLAN-01-own.md', body)

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['dependency_status'] == 'absent'
        assert row['admission'] == _orch.DEPENDENCY_ADMITTED

    def test_the_payload_names_its_populations(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('none'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        assert result['specs_total'] == 1
        assert result['specs_scanned'] == 1
        assert sum(row['count'] for row in result['admission_tally']) == 1
        assert {row['admission'] for row in result['admission_tally']} == set(_orch.DEPENDENCY_ADMISSION_STATES)

    def test_an_unreadable_dependency_row_is_indeterminate_not_absent(self, plan_context):
        # The ledger omits an unreadable row from plans precisely so absence is
        # never read as "no such row"; the dependency read must honour that.
        _write_status(plan_context, [_row('PLAN-01')])
        queue = _epic_dir(plan_context) / 'queue' / 'PLAN-05.json'
        queue.write_text('{not json', encoding='utf-8')
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('PLAN-05'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['admission'] == _orch.DEPENDENCY_INDETERMINATE
        assert row['dependencies'][0]['state'] == _orch.DEPENDENCY_STATE_UNREADABLE

    def test_a_dependency_status_outside_the_vocabulary_is_unreadable(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        queue = _epic_dir(plan_context) / 'queue' / 'PLAN-07.json'
        queue.write_text(json.dumps({**_row('PLAN-07'), 'status': 'bogus', 'seq': 7}), encoding='utf-8')
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('PLAN-07'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['dependencies'][0]['state'] == _orch.DEPENDENCY_STATE_UNREADABLE
        assert row['admission'] == _orch.DEPENDENCY_INDETERMINATE

    def test_an_unreadable_archived_row_is_indeterminate(self, plan_context):
        # The archive's unreadable rows are unioned into the same id set: a
        # corrupt archived row is not proof the dependency is absent.
        _write_status(plan_context, [_row('PLAN-01')])
        archive = _epic_dir(plan_context) / 'queue' / 'archive'
        archive.mkdir(parents=True, exist_ok=True)
        (archive / 'PLAN-09.json').write_text('{not json', encoding='utf-8')
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('PLAN-09'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['dependencies'][0]['state'] == _orch.DEPENDENCY_STATE_UNREADABLE
        assert row['admission'] == _orch.DEPENDENCY_INDETERMINATE


def _epic_tree_bytes(plan_context) -> dict[str, bytes]:
    root = _epic_dir(plan_context)
    return {str(path.relative_to(root)): path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}


#: The 1-based line of the canonical bullet in :func:`_dependency_spec`, and of a
#: line appended under a ``## Notes`` heading by :func:`_spec_with_note`.
_DEPENDENCY_BULLET_LINE = 13
_NOTE_LINE = 17


def _spec_with_note(depends_on: str, note: str) -> str:
    return f'{_dependency_spec(depends_on)}\n## Notes\n\n{note}\n'


class TestCorpusDependenciesReadsDeclarationsNotMentions:
    """A sentence naming a plan is admitted; a malformed declaration is refused with its line."""

    @pytest.mark.parametrize(
        'note',
        ['The gate depends on PLAN-02 for its reader.', '- OBSERVED: this reader depends on PLAN-02'],
        ids=['sentence', 'bullet'],
    )
    def test_a_sentence_mentioning_a_dependency_is_admitted(self, plan_context, note):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='staged')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _spec_with_note('none', note))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['dependency_status'] == 'none'
        assert row['admission'] == _orch.DEPENDENCY_ADMITTED
        assert row['reason'] == ''

    def test_the_same_words_as_a_declaration_are_not_admitted(self, plan_context):
        # Control: the sentence row with the label moved to the head of its line.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='staged')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _spec_with_note('none', 'Depends on PLAN-02 for its reader.'))

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['dependency_status'] == _orch.DEPENDENCY_UNREADABLE
        assert row['admission'] == _orch.DEPENDENCY_INDETERMINATE

    @pytest.mark.parametrize(
        'bullet',
        ['Depends  on: PLAN-02', '**Depends** on: PLAN-02', '__Depends on__: PLAN-02'],
        ids=['two-spaces', 'bold-first-word', 'underscore-bold'],
    )
    def test_a_spaced_or_formatted_declaration_blocks_on_its_dependency(self, plan_context, bullet):
        # The single-space twin is `test_a_dependency_on_a_staged_plan_blocks_and_names_it`.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='staged')])
        body = _dependency_spec('PLAN-02').replace('- Depends on: PLAN-02', f'- {bullet}')
        _write_spec_body(plan_context, 'PLAN-01-own.md', body)

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['dependency_status'] == 'parsed'
        assert row['admission'] == _orch.DEPENDENCY_BLOCKED
        assert 'PLAN-02' in row['reason']

    @pytest.mark.parametrize(
        ('depends_on', 'note', 'line'),
        [
            ('02', '', _DEPENDENCY_BULLET_LINE),
            ('version two please', '', _DEPENDENCY_BULLET_LINE),
            ('none', '- Depends  on: PLAN-02', _NOTE_LINE),
            ('none', '- **Depends** on: PLAN-02', _NOTE_LINE),
            ('none', '- Depends on 02', _NOTE_LINE),
            ('none', '- Depends on: PLAN-02', _NOTE_LINE),
        ],
        ids=[
            'id-without-prefix',
            'no-plan-id',
            'two-spaces-other-heading',
            'formatted-label-other-heading',
            'id-without-prefix-other-heading',
            'other-heading',
        ],
    )
    def test_a_malformed_declaration_is_refused_with_its_line_and_writes_nothing(
        self, plan_context, depends_on, note, line
    ):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='staged')])
        body = _spec_with_note(depends_on, note) if note else _dependency_spec(depends_on)
        _write_spec_body(plan_context, 'PLAN-01-own.md', body)
        before = _epic_tree_bytes(plan_context)

        result = _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        row = _dependency_row(result, 'PLAN-01-own.md')
        assert row['dependency_status'] == _orch.DEPENDENCY_UNREADABLE
        assert row['dependencies'] == []
        assert row['admission'] == _orch.DEPENDENCY_INDETERMINATE
        assert 'PLAN-01-own.md' in row['reason']
        assert f'line {line}: ' in row['reason']
        assert _epic_tree_bytes(plan_context) == before

    def test_an_admitted_read_writes_nothing(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('none'))
        before = _epic_tree_bytes(plan_context)

        _orch.cmd_corpus_dependencies(_DEPENDENCIES_ARGS)

        assert _epic_tree_bytes(plan_context) == before


class TestStepFourConsumesTheDependencyGate:
    def test_step_four_names_the_dependency_test(self):
        step = _step_4_section()

        assert 'corpus dependencies' in step
        assert 'Dependencies satisfied' in step
        assert 'indeterminate' in step


# =============================================================================
# The settled overlap intent
# =============================================================================


def _two_shared_surface(*, append: bool) -> list[str]:
    marker = ' [append]' if append else ''
    return [f'- OBSERVED: `{SHARED_PATH}`, `{OTHER_PATH}`{marker}']


class TestOverlapIntentWeights:
    """The four pairings; an unmarked pair counts exactly as before."""

    def test_a_single_unmarked_shared_file_keeps_count_and_prompt(self, plan_context):
        # The Done-when's own control: one shared file, no marking → count 1 and
        # no prompt, exactly as the count read before the intent existed.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='launched')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=[f'- OBSERVED: `{SHARED_PATH}`'])
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=[f'- OBSERVED: `{SHARED_PATH}`, `{OTHER_PATH}`'])

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        row = next(row for row in result['file_overlap_matches'] if row['spec'] == 'PLAN-01-alpha.md')
        assert row['overlap_count'] == 1
        comparison = next(row for row in result['spec_comparisons'] if row['spec'] == 'PLAN-01-alpha.md')
        assert comparison['max_shared_file_count'] == 1
        assert comparison['overlap_prompt_required'] is False

    def test_unmarked_pair_keeps_the_raw_count_and_prompt(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='launched')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_two_shared_surface(append=False))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_two_shared_surface(append=False))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        row = next(row for row in result['file_overlap_matches'] if row['spec'] == 'PLAN-01-alpha.md')
        assert row['overlap_count'] == 2
        assert row['overlap_weight'] == 2.0
        comparison = next(row for row in result['spec_comparisons'] if row['spec'] == 'PLAN-01-alpha.md')
        assert comparison['max_shared_file_count'] == 2
        assert comparison['overlap_prompt_required'] is True

    def test_append_append_is_reduced_below_the_prompt(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='launched')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_two_shared_surface(append=True))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_two_shared_surface(append=True))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        row = next(row for row in result['file_overlap_matches'] if row['spec'] == 'PLAN-01-alpha.md')
        assert row['overlap_count'] == 2
        assert row['overlap_weight'] == 1.0
        assert row['spec_intent'] == 'append'
        assert row['candidate_intent'] == 'append'
        comparison = next(row for row in result['spec_comparisons'] if row['spec'] == 'PLAN-01-alpha.md')
        assert comparison['max_shared_file_count'] == 1.0
        assert comparison['overlap_prompt_required'] is False

    def test_append_beside_rewrite_keeps_full_weight(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='launched')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_two_shared_surface(append=True))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_two_shared_surface(append=False))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        row = next(row for row in result['file_overlap_matches'] if row['spec'] == 'PLAN-01-alpha.md')
        assert row['overlap_weight'] == 2.0
        assert (row['spec_intent'], row['candidate_intent']) == ('append', 'rewrite')

    def test_rewrite_beside_append_keeps_full_weight(self, plan_context):
        # The other direction of the same pairing: the spec rewrites, the
        # candidate appends. The rewriting side can clobber the append.
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='launched')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_two_shared_surface(append=False))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_two_shared_surface(append=True))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        row = next(row for row in result['file_overlap_matches'] if row['spec'] == 'PLAN-01-alpha.md')
        assert row['overlap_weight'] == 2.0
        assert (row['spec_intent'], row['candidate_intent']) == ('rewrite', 'append')

    def test_each_shared_files_intent_is_published(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='launched')])
        _write_spec(plan_context, 'PLAN-01-alpha.md', surface_lines=_two_shared_surface(append=True))
        _write_spec(plan_context, 'PLAN-02-beta.md', surface_lines=_two_shared_surface(append=True))

        result = cmd_corpus_cross_check(_CROSS_CHECK_ARGS)

        row = next(row for row in result['file_overlap_matches'] if row['spec'] == 'PLAN-01-alpha.md')
        assert sorted(row['shared_file_intents'].split(';')) == sorted(
            [f'{SHARED_PATH}=append/append', f'{OTHER_PATH}=append/append']
        )


# =============================================================================
# corpus enumerate carries the deliverable count
# =============================================================================


class TestEnumerateDeliverableCount:
    def test_a_row_reports_its_numbered_item_count(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('none', '1. first\n2. second'))

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        row = next(row for row in result['rows'] if row['id'] == 'PLAN-01')
        assert row['deliverable_count'] == 2
        assert row['deliverable_status'] == _orch.DELIVERABLE_PARSED

    def test_an_uncountable_section_is_reported_not_zeroed(self, plan_context):
        _write_status(plan_context, [_row('PLAN-01')])
        _write_spec_body(plan_context, 'PLAN-01-own.md', _dependency_spec('none', 'A prose paragraph.'))

        result = cmd_corpus_enumerate(_ENUMERATE_ARGS)

        row = next(row for row in result['rows'] if row['id'] == 'PLAN-01')
        assert row['deliverable_status'] == _orch.DELIVERABLE_UNREADABLE
        tally = {entry['deliverable_status']: entry['count'] for entry in result['deliverable_state_tally']}
        assert tally[_orch.DELIVERABLE_UNREADABLE] == 1
