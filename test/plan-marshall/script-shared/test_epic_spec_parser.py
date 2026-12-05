#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the epic-spec parser — entry-shape resolution and the three-class verdict.

Subject: ``plan-marshall:script-shared``'s ``epic_spec_parser``, the marketplace's
SINGLE reader of the ``## Expected Surface`` grammar. Both the orchestrator's
disjointness gate and ``pm-plugin-development:tools-epic-surface-partition``
consume it, so its coverage lives with the module rather than with either
consumer.

Entry SHAPE — whether an entry is an ownership claim or a lead the spec has not
settled — is resolved per ENTRY by the marker rules named (a) to (d) in the
subject, and the shape clusters below cover each rule independently: a positive
control, a negative control over wording that must NOT fire, a near-miss whose
marker sits where the rule does not read, a matched negative that no spec-level
resolution could produce, and an additivity control pinning that a marked entry
keeps its membership of ``claimed``.

Markdown-notation tolerance — code-block masking, label prefixes, heading
spelling — is the sibling cluster, in ``test_epic_spec_parser_notation.py``.
Every corpus is built under ``tmp_path``: the real orchestrator store is neither
read nor written, including by the corpus-oracle cluster, which reproduces the
live corpus's wording rather than reading it.
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest

from conftest import load_script_module

#: The subject, addressed by three module-level string constants so the loader
#: call stays statically resolvable to ``test_conftest_loader_contract``'s walker.
#: ``register=False`` because only the returned module is needed here, and the
#: stem ``epic_spec_parser`` is imported plainly by the partition suites —
#: publishing under it would displace theirs and trip the collision guard.
_BUNDLE = 'plan-marshall'
_SKILL = 'script-shared'
_SCRIPT = 'epic_spec_parser.py'

spec_parser = load_script_module(_BUNDLE, _SKILL, _SCRIPT, register=False)


# --- scaffolding -------------------------------------------------------------


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository root carrying the top-level entries the parser roots against."""
    root = tmp_path / 'repo'
    (root / 'test').mkdir(parents=True)
    (root / 'marketplace').mkdir(parents=True)
    (root / 'pyproject.toml').write_text('[tool]\n', encoding='utf-8')
    return root


@pytest.fixture
def plans(tmp_path: Path) -> Path:
    """An epic's ``plans/`` directory, empty."""
    directory = tmp_path / 'plans'
    directory.mkdir()
    return directory


def write_spec(plans_dir: Path, name: str, body: str) -> Path:
    path = plans_dir / name
    path.write_text(body, encoding='utf-8')
    return path


def claim_for(plans_dir: Path, repo_root: Path, name: str, body: str):
    return spec_parser.classify_spec(write_spec(plans_dir, name, body), repo_root)


def paths(entries) -> set[str]:
    return {entry.path for entry in entries}


# --- entry shapes ------------------------------------------------------------

SHAPES_SPEC = """# PLAN-100

## Expected Surface

- Adds `test/alpha/` and `test/alpha/**`
- Adds `test/alpha/test_one.py`, `test/alpha/test_two.py`
- Adds `test/beta/test_*.py`
- Touches `marketplace/bundles/demo/SKILL.md`
"""


@pytest.fixture
def shapes_claim(repo: Path, plans: Path):
    return claim_for(plans, repo, 'PLAN-100.md', SHAPES_SPEC)


@pytest.mark.parametrize(
    ('path', 'kind'),
    [
        ('test/alpha/', spec_parser.KIND_DIRECTORY),
        ('test/alpha/**', spec_parser.KIND_RECURSIVE_GLOB),
        ('test/alpha/test_one.py', spec_parser.KIND_FILE),
        ('test/beta/test_*.py', spec_parser.KIND_FILENAME_GLOB),
        ('marketplace/bundles/demo/SKILL.md', spec_parser.KIND_FILE),
    ],
    ids=['directory', 'recursive_glob', 'named_file', 'filename_glob', 'non_test_root'],
)
def test_entry_shape_resolves_with_its_kind(shapes_claim, path: str, kind: str) -> None:
    resolved = {entry.path: entry.kind for entry in shapes_claim.claimed}

    assert resolved[path] == kind


def test_comma_separated_entries_in_one_bullet_all_resolve(shapes_claim) -> None:
    assert {'test/alpha/test_one.py', 'test/alpha/test_two.py'} <= paths(shapes_claim.claimed)


def test_non_test_root_entry_resolves(shapes_claim) -> None:
    assert 'marketplace/bundles/demo/SKILL.md' in paths(shapes_claim.claimed)


@pytest.mark.parametrize(
    'sibling',
    ['`test_*.py`', '`.../test_*.py`'],
    ids=['bare_sibling', 'ellipsis_slash'],
)
def test_relative_entry_resolves_against_the_bullets_rooted_base(repo: Path, plans: Path, sibling: str) -> None:
    body = f'# PLAN-101\n\n## Expected Surface\n\n- Adds `test/delta/**` and its {sibling} modules\n'

    claim = claim_for(plans, repo, 'PLAN-101.md', body)

    assert paths(claim.claimed) == {'test/delta/**', 'test/delta/test_*.py'}


def test_dot_slash_first_entry_leaves_its_siblings_repo_relative(repo: Path, plans: Path) -> None:
    """A ``./`` prefix on the bullet's FIRST entry does not poison the base.

    The prefix normalises away before the base is taken, so later relative
    siblings resolve against the real parent. A retained ``./`` would make the
    base ``./test/delta/`` and resolve every sibling to a path no test module
    carries — an entry that silently claims nothing instead of the sibling.
    """
    body = '# PLAN-103\n\n## Expected Surface\n\n- Adds `./test/delta/**` and its `test_*.py` modules\n'

    claim = claim_for(plans, repo, 'PLAN-103.md', body)

    assert paths(claim.claimed) == {'test/delta/**', 'test/delta/test_*.py'}


def test_relative_entry_without_a_base_is_recorded_unresolved(repo: Path, plans: Path) -> None:
    body = '# PLAN-102\n\n## Expected Surface\n\n- Adds `test/alpha/test_one.py`\n- Adds `test_orphan_*.py`\n'

    claim = claim_for(plans, repo, 'PLAN-102.md', body)

    assert claim.unresolved == ('test_orphan_*.py',)
    assert paths(claim.claimed) == {'test/alpha/test_one.py'}


def test_bare_filename_after_a_rooted_entry_is_reported_unresolved(repo: Path, plans: Path) -> None:
    """A bare filename reaches ``unresolved`` instead of being dropped in silence.

    The single-segment filter admitted only a glob or an entry that already exists
    at the repository root, so ``b.py`` was neither claimed nor reported: the
    declared surface silently lost an entry. Joining it to the bullet's base would
    claim a path the author never wrote, which is why it is REPORTED rather than
    guessed at.
    """
    body = '# PLAN-104\n\n## Expected Surface\n\n- Touches `marketplace/x/a.py` and `b.py`\n'

    claim = claim_for(plans, repo, 'PLAN-104.md', body)

    assert claim.unresolved == ('b.py',)
    assert paths(claim.claimed) == {'marketplace/x/a.py'}


def test_a_dotted_symbol_is_not_read_as_a_bare_filename(repo: Path, plans: Path) -> None:
    """``monkeypatch.delitem`` carries a suffix no file carries, so it is no candidate.

    This is the negative control for the widened filter: the vocabulary that admits
    ``b.py`` must not admit an attribute path, or the parser invents a surface
    entry for every symbol a spec mentions.
    """
    body = '# PLAN-105\n\n## Expected Surface\n\n- Touches `monkeypatch.delitem` behaviour only.\n'

    claim = claim_for(plans, repo, 'PLAN-105.md', body)

    assert claim.unresolved == ()
    assert claim.claimed == ()
    assert claim.spec_class == spec_parser.CLASS_PROSE


def test_a_root_level_file_name_and_a_sibling_glob_still_resolve(repo: Path, plans: Path) -> None:
    """The preserved half: ``pyproject.toml`` and ``test_*.py`` resolve as before."""
    body = '# PLAN-106\n\n## Expected Surface\n\n- Touches `pyproject.toml`\n- Adds `test/**` and its `test_*.py` modules\n'

    claim = claim_for(plans, repo, 'PLAN-106.md', body)

    assert claim.unresolved == ()
    assert paths(claim.claimed) == {'pyproject.toml', 'test/**', 'test/test_*.py'}


# --- entry shape: rule (a), the lead marker ----------------------------------
#
# A HYPOTHESIS label or the verify-at-outline deferral phrase marks a path the
# spec POINTS AT rather than claims. Every fixture in this section is free of
# rule (b)'s marker, so each assertion is about rule (a) alone.


def _shape_of(plans: Path, repo: Path, plan_id: str, bullet: str, path: str) -> str:
    """Resolve ONE bullet's entry and return the shape the parser gave it.

    The one construction every entry-shape row below shares, so a row states only
    the bullet it is about and the verdict it expects.
    """
    body = f'# {plan_id}\n\n## Expected Surface\n\n{bullet}'
    claim = claim_for(plans, repo, f'{plan_id}.md', body)
    # The subject is loaded dynamically, so its entries are untyped to the
    # checker; the cast states the shape's real type rather than widening this
    # helper's own return annotation to ``Any``.
    return cast(str, next(entry for entry in claim.claimed if entry.path == path).shape)


#: ``(spec id, bullet, path, resolved shape)`` for rule (a). The two LEAD rows
#: are INDEPENDENT signals — a HYPOTHESIS label and the verify-at-outline phrase —
#: so a rule reading only the label leaves the second row a claim. The CLAIM row
#: is the negative control, in the corpus's own whole-tree wording: a plan that
#: deliberately crosses the entire tree declares exactly this shape, and marking
#: it a lead would demote a real ownership claim and hand the whole tree back to
#: the contested set.
_RULE_A_CASES = [
    (
        'PLAN-200',
        "- HYPOTHESIS: guards across `test/omega/**` carrying a path literal — R1's output\n",
        'test/omega/**',
        spec_parser.SHAPE_LEAD,
    ),
    (
        'PLAN-201',
        '- OBSERVED: `test/omega/` or a sibling the tree indicates (verify-at-outline)\n',
        'test/omega/',
        spec_parser.SHAPE_LEAD,
    ),
    (
        'PLAN-202',
        "- OBSERVED: `test/` — ⛔ **the whole tree.** The rule's findings do not respect "
        "slice boundaries, so this plan's surface is the test tree entire\n",
        'test/',
        spec_parser.SHAPE_CLAIM,
    ),
]

_RULE_A_IDS = [
    'hypothesis-label-marks-a-lead',
    'verify-at-outline-phrase-marks-a-lead',
    'a-whole-tree-declaration-stays-a-claim',
]


@pytest.mark.parametrize('plan_id,bullet,path,shape', _RULE_A_CASES, ids=_RULE_A_IDS)
def test_rule_a_resolves_the_entry_shape(
    repo: Path, plans: Path, plan_id: str, bullet: str, path: str, shape: str
) -> None:
    assert _shape_of(plans, repo, plan_id, bullet, path) == shape


def test_a_lead_entry_keeps_its_membership_of_claimed(repo: Path, plans: Path) -> None:
    """Additivity control for rule (a).

    The shape is an ADDED field, never a re-partition. Were a lead routed into a
    third accumulator instead, the orchestrator's queue cell and its disjointness
    input would silently shrink, and a colliding plan would read as disjoint.
    """
    body = '# PLAN-203\n\n## Expected Surface\n\n- HYPOTHESIS: sweeps across `test/omega/**` (verify-at-outline)\n'

    claim = claim_for(plans, repo, 'PLAN-203.md', body)

    assert paths(claim.claimed) == {'test/omega/**'}
    assert claim.excluded == ()
    assert [entry.shape for entry in claim.claimed] == [spec_parser.SHAPE_LEAD]


def test_one_declarative_spec_carries_both_a_claim_and_a_lead(repo: Path, plans: Path) -> None:
    """Matched negative control: the OLD per-spec-class resolution cannot pass this.

    Both entries live in ONE spec, so they share one ``spec_class``. Any
    resolution that read entry shape off that class must give them the SAME
    shape and fail here; only a per-entry rule can give them different ones.
    """
    body = (
        '# PLAN-204\n\n## Expected Surface\n\n'
        '- OBSERVED: `test/alpha/test_one.py` — the module this plan rewrites\n'
        "- HYPOTHESIS: further instances across `test/omega/**` — R1's output "
        '(verify-at-outline)\n'
    )

    claim = claim_for(plans, repo, 'PLAN-204.md', body)
    shapes = {entry.path: entry.shape for entry in claim.claimed}

    assert claim.spec_class == spec_parser.CLASS_DECLARATIVE
    assert shapes == {
        'test/alpha/test_one.py': spec_parser.SHAPE_CLAIM,
        'test/omega/**': spec_parser.SHAPE_LEAD,
    }


# --- entry shape: rule (b), the collection constraint ------------------------
#
# A bullet citing pytest's ``testpaths`` key states where the runner COLLECTS
# from — a constraint the plan's own test location must satisfy, not a claim on
# that tree. Every fixture in this section is free of rule (a)'s markers, so each
# assertion is about rule (b) alone.


def test_a_testpaths_collection_constraint_resolves_its_entry_to_a_lead(repo: Path, plans: Path) -> None:
    """Rule (b) — positive control, in the corpus's own wording.

    The marker sits in the bullet's trailing commentary, which contributes no
    entry of its own; the shape is still resolved from the whole bullet, so the
    head's ``test/`` is marked by it.
    """
    body = (
        '# PLAN-210\n\n## Expected Surface\n\n'
        "- OBSERVED: that script's tests, under `test/` — `pyproject.toml` sets "
        '`testpaths = ["test"]`, so a module outside that tree is never collected\n'
    )

    claim = claim_for(plans, repo, 'PLAN-210.md', body)
    entry = next(entry for entry in claim.claimed if entry.path == 'test/')

    assert entry.shape == spec_parser.SHAPE_LEAD


def test_an_observed_bullet_without_the_constraint_stays_a_claim(repo: Path, plans: Path) -> None:
    """Negative control: the same entry, the same label, no collection constraint."""
    body = (
        '# PLAN-211\n\n## Expected Surface\n\n'
        "- OBSERVED: that script's tests, under `test/` — the home this plan adds them to\n"
    )

    claim = claim_for(plans, repo, 'PLAN-211.md', body)
    entry = next(entry for entry in claim.claimed if entry.path == 'test/')

    assert entry.shape == spec_parser.SHAPE_CLAIM


def test_a_collection_constraint_entry_keeps_its_membership_of_claimed(repo: Path, plans: Path) -> None:
    """Additivity control for rule (b), matching rule (a)'s."""
    body = (
        '# PLAN-212\n\n## Expected Surface\n\n'
        '- OBSERVED: tests under `test/` — `testpaths` decides where they are collected\n'
    )

    claim = claim_for(plans, repo, 'PLAN-212.md', body)

    assert paths(claim.claimed) == {'test/'}
    assert claim.excluded == ()
    assert [entry.shape for entry in claim.claimed] == [spec_parser.SHAPE_LEAD]


def test_one_declarative_spec_carries_both_a_claim_and_a_collection_constraint(repo: Path, plans: Path) -> None:
    """Matched negative control for rule (b), matching rule (a)'s.

    One spec, one ``spec_class``, two different entry shapes — unreachable for
    any resolution taken at spec level.
    """
    body = (
        '# PLAN-213\n\n## Expected Surface\n\n'
        '- OBSERVED: `test/alpha/test_one.py` — the module this plan adds\n'
        '- OBSERVED: it must sit under `test/` — `testpaths` decides what is collected\n'
    )

    claim = claim_for(plans, repo, 'PLAN-213.md', body)
    shapes = {entry.path: entry.shape for entry in claim.claimed}

    assert claim.spec_class == spec_parser.CLASS_DECLARATIVE
    assert shapes == {
        'test/alpha/test_one.py': spec_parser.SHAPE_CLAIM,
        'test/': spec_parser.SHAPE_LEAD,
    }


def test_the_label_and_constraint_rules_fire_independently(repo: Path, plans: Path) -> None:
    """Neither rule needs the other's marker present to fire.

    Guards against a collapsed implementation that required both signals, which
    would pass every positive control above only if each fixture happened to
    carry both markers.
    """
    lead_only = claim_for(
        plans,
        repo,
        'PLAN-214.md',
        '# PLAN-214\n\n## Expected Surface\n\n- HYPOTHESIS: `test/omega/**`\n',
    )
    constraint_only = claim_for(
        plans,
        repo,
        'PLAN-215.md',
        '# PLAN-215\n\n## Expected Surface\n\n- OBSERVED: `test/omega/` — `testpaths` decides collection\n',
    )

    assert [entry.shape for entry in lead_only.claimed] == [spec_parser.SHAPE_LEAD]
    assert [entry.shape for entry in constraint_only.claimed] == [spec_parser.SHAPE_LEAD]


# --- entry shape: rule (c), the cross-plan reference -------------------------
#
# A bullet whose CLAIM cites ANOTHER plan's surface possessively is quoting that
# plan's ownership, not asserting its own. Reading such a citation as a claim
# makes the citing plan a co-owner of the cited plan's whole slice. Every fixture
# in this section is free of the other rules' markers, so each assertion is about
# rule (c) alone.
#
# The scope narrowing is the rule's near-miss risk and is controlled for below: a
# citation in the CLAIM HEAD is a reference, while the same citation in the
# trailing commentary annotates a claim the bullet makes in its own right.


#: ``(spec id, bullet, path, resolved shape)`` for rule (c), every row a claim
#: head. The two citation forms the corpus uses — a full identifier and the
#: ordinal of the slice a sibling holds — are independent, so a rule reading only
#: the identifier form leaves the ordinal row owning that slice. The
#: absent-identifier row pins that the rule is keyed on the published plan-id
#: GRAMMAR rather than on any list of plans. The two CLAIM rows are the negative
#: controls: naming a sibling without the possessive is how a spec records an
#: overlap it takes knowingly, and ``CWE-1333`` wears the bare
#: ``{SLUG}-{DIGITS}`` shape a code-slug plan id takes, so reading a standards
#: citation as a plan citation would demote the claim standing beside it.
_RULE_C_CASES = [
    (
        'PLAN-220',
        "- OBSERVED: run 2 → PLAN-040's sixteen entries under `test/omega/`\n",
        'test/omega/',
        spec_parser.SHAPE_LEAD,
    ),
    (
        'PLAN-221',
        "- OBSERVED: slice `050`'s ten directories under `test/omega/`\n",
        'test/omega/',
        spec_parser.SHAPE_LEAD,
    ),
    (
        'PLAN-224',
        "- OBSERVED: PLAN-ZETA-777's four directories under `test/omega/`\n",
        'test/omega/',
        spec_parser.SHAPE_LEAD,
    ),
    (
        'PLAN-223',
        '- OBSERVED: `test/omega/` alongside PLAN-040\n',
        'test/omega/',
        spec_parser.SHAPE_CLAIM,
    ),
    (
        'PLAN-227',
        "- OBSERVED: `test/omega/` bounded by CWE-1333's total budget\n",
        'test/omega/',
        spec_parser.SHAPE_CLAIM,
    ),
]

_RULE_C_IDS = [
    'full-identifier-citation-marks-a-lead',
    'slice-ordinal-citation-marks-a-lead',
    'an-identifier-form-absent-from-the-corpus-is-still-read',
    'naming-a-plan-without-the-possessive-stays-a-claim',
    'a-possessive-over-a-non-plan-token-stays-a-claim',
]


@pytest.mark.parametrize('plan_id,bullet,path,shape', _RULE_C_CASES, ids=_RULE_C_IDS)
def test_rule_c_resolves_the_entry_shape(
    repo: Path, plans: Path, plan_id: str, bullet: str, path: str, shape: str
) -> None:
    assert _shape_of(plans, repo, plan_id, bullet, path) == shape


def test_a_citation_in_the_trailing_commentary_leaves_the_claim_intact(repo: Path, plans: Path) -> None:
    """Rule (c) — near-miss control, and the reason the rule reads the head alone.

    This bullet claims the named file outright and merely notes whose tree it
    sits in. A rule reading the whole bullet would demote it — and with it most
    of the corpus, since a spec routinely names its neighbours when it explains
    a claim.

    The commentary cites a ``PLAN-``-prefixed sibling, because that is the only
    citation form the rule can SEE. A bare code-slug sibling matches nothing
    since the rule was keyed on the prefix, so a fixture citing one would leave
    this control passing identically whether rule (c) reads the head or the whole
    bullet — a near-miss that no longer misses. The first assertion pins the
    citation as visible, so the control cannot decay back into that state.
    """
    body = (
        '# PLAN-222\n\n## Expected Surface\n\n'
        '- OBSERVED: `test/omega/test_one.py` — D3 ⛔ '
        "**PLAN-040's surface; see D3 for why it is taken here**\n"
    )

    assert spec_parser._CROSS_PLAN_REFERENCE_RE.search(body)

    claim = claim_for(plans, repo, 'PLAN-222.md', body)
    entry = next(entry for entry in claim.claimed if entry.path == 'test/omega/test_one.py')

    assert entry.shape == spec_parser.SHAPE_CLAIM


@pytest.mark.parametrize(
    ('name', 'head', 'shape'),
    [
        (
            'PLAN-226.md',
            "PLAN-226's own tests under `test/omega/`",
            spec_parser.SHAPE_CLAIM,
        ),
        (
            'PLAN-226.md',
            "PLAN-040's sixteen entries under `test/omega/`",
            spec_parser.SHAPE_LEAD,
        ),
    ],
    ids=['own_identifier', 'another_plans_identifier'],
)
def test_the_possessive_is_read_relative_to_who_is_citing(
    repo: Path, plans: Path, name: str, head: str, shape: str
) -> None:
    """Rule (c) means ANOTHER plan's — the matched pair that pins both directions.

    One spec, one claim head, one possessive; only the identifier differs. Its
    OWN identifier is the most direct wording available for asserting ownership,
    so demoting it drops the module from ``claimed`` to ``not_derivable`` — the
    inverse of the co-ownership defect the rule closes. A rule keyed on the
    possessive SHAPE alone gives both rows the same shape and fails one of them
    whichever way it is written.
    """
    body = f'# {name[:-3]}\n\n## Expected Surface\n\n- OBSERVED: {head}\n'

    claim = claim_for(plans, repo, name, body)
    entry = next(entry for entry in claim.claimed if entry.path == 'test/omega/')

    assert entry.shape == shape


def test_a_cross_plan_reference_entry_keeps_its_membership_of_claimed(repo: Path, plans: Path) -> None:
    """Additivity control for rule (c), matching rules (a) and (b)."""
    body = "# PLAN-225\n\n## Expected Surface\n\n- OBSERVED: PLAN-040's sixteen entries under `test/omega/`\n"

    claim = claim_for(plans, repo, 'PLAN-225.md', body)

    assert paths(claim.claimed) == {'test/omega/'}
    assert claim.excluded == ()
    assert [entry.shape for entry in claim.claimed] == [spec_parser.SHAPE_LEAD]


# --- entry shape: rule (d), the hedged conditional claim ---------------------
#
# A bullet that names a span and then WITHDRAWS it in its own words is not
# claiming that span. The withdrawal routinely sits in the trailing commentary,
# so this rule reads the whole bullet — the opposite scope to rule (c), and the
# reason the two are covered apart.


def test_a_withdrawn_span_resolves_its_entries_to_a_lead(repo: Path, plans: Path) -> None:
    """Rule (d) — positive control, in the corpus's own wording.

    The bullet names a whole subtree and states in the same breath that the plan
    touches almost none of it. Reading the span as ownership contests every
    module beneath it.
    """
    body = (
        '# PLAN-230\n\n## Expected Surface\n\n'
        "- OBSERVED: the tests for this plan's **own** production changes, under "
        '`test/omega/` in the directory mirroring each changed skill. ⚠️ **Only where a '
        'D2 seam requires its own test** — this plan does not otherwise edit `test/**`\n'
    )

    claim = claim_for(plans, repo, 'PLAN-230.md', body)
    entry = next(entry for entry in claim.claimed if entry.path == 'test/omega/')

    assert entry.shape == spec_parser.SHAPE_LEAD


@pytest.mark.parametrize(
    ('name', 'bullet'),
    [
        (
            'PLAN-231.md',
            "- OBSERVED: the tests for this plan's **own** production changes, under "
            '`test/omega/` in the directory mirroring each changed skill\n',
        ),
        ('PLAN-232.md', '- OBSERVED: `test/omega/` — D6 only ⛔ (re-scoped; see D6)\n'),
    ],
    ids=['no_withdrawal_clause', 'only_as_emphasis'],
)
def test_a_span_without_a_withdrawal_stays_a_claim(repo: Path, plans: Path, name: str, bullet: str) -> None:
    """Rule (d) — negative and near-miss controls.

    The first is the same whole-subtree span with the withdrawal removed: breadth
    alone is not a withdrawal, and demoting on breadth would exempt every wide
    claim from ownership. The second carries the word the rule reads used as
    ordinary emphasis rather than as a restriction on the claim.
    """
    body = f'# {name[:-3]}\n\n## Expected Surface\n\n{bullet}'

    claim = claim_for(plans, repo, name, body)
    entry = next(entry for entry in claim.claimed if entry.path == 'test/omega/')

    assert entry.shape == spec_parser.SHAPE_CLAIM


def test_either_withdrawal_phrasing_marks_the_bullet_on_its_own(repo: Path, plans: Path) -> None:
    """Rule (d)'s two phrasings are independent signals.

    A restriction on the claim and a denial of further coverage each say the same
    thing about the span; requiring both would leave a bullet carrying one of
    them owning what it withdrew.
    """
    restriction = claim_for(
        plans,
        repo,
        'PLAN-233.md',
        '# PLAN-233\n\n## Expected Surface\n\n- OBSERVED: `test/omega/`, only where a seam requires its own test\n',
    )
    denial = claim_for(
        plans,
        repo,
        'PLAN-234.md',
        '# PLAN-234\n\n## Expected Surface\n\n'
        '- OBSERVED: `test/omega/` — this plan does not otherwise edit that tree\n',
    )

    assert [entry.shape for entry in restriction.claimed] == [spec_parser.SHAPE_LEAD]
    assert [entry.shape for entry in denial.claimed] == [spec_parser.SHAPE_LEAD]


def test_a_hedged_claim_entry_keeps_its_membership_of_claimed(repo: Path, plans: Path) -> None:
    """Additivity control for rule (d), matching the other three."""
    body = (
        '# PLAN-235\n\n## Expected Surface\n\n- OBSERVED: `test/omega/` — this plan does not otherwise edit that tree\n'
    )

    claim = claim_for(plans, repo, 'PLAN-235.md', body)

    assert paths(claim.claimed) == {'test/omega/'}
    assert claim.excluded == ()
    assert [entry.shape for entry in claim.claimed] == [spec_parser.SHAPE_LEAD]


def test_the_residual_rules_fire_independently_of_each_other(repo: Path, plans: Path) -> None:
    """Rules (c) and (d) each fire with the other's marker absent.

    Guards against a collapsed implementation that demanded both signals, which
    would pass each positive control above only because the live driver bullets
    happen to carry a citation and a hedge in close company.
    """
    citation_only = claim_for(
        plans,
        repo,
        'PLAN-236.md',
        "# PLAN-236\n\n## Expected Surface\n\n- OBSERVED: PLAN-040's entries under `test/omega/`\n",
    )
    hedge_only = claim_for(
        plans,
        repo,
        'PLAN-237.md',
        '# PLAN-237\n\n## Expected Surface\n\n- OBSERVED: `test/omega/`, only where a seam requires it\n',
    )

    assert [entry.shape for entry in citation_only.claimed] == [spec_parser.SHAPE_LEAD]
    assert [entry.shape for entry in hedge_only.claimed] == [spec_parser.SHAPE_LEAD]


# --- the corpus oracle rows --------------------------------------------------
#
# The live-corpus entries the four rules must resolve to leads, each named by its
# spec, together with the whole-tree claims that must SURVIVE. The corpus's own
# wording is reproduced here rather than read from the orchestrator store, so the
# assertions are about the RULES and this suite stays hermetic.

_ORACLE_CORPUS = {
    'PLAN-105.md': (
        '# PLAN-105\n\n## Expected Surface\n\n'
        "- OBSERVED: `test/pm-plugin-development/plugin-doctor/` — D3's tests\n"
        "- OBSERVED: slice `050`'s ten directories under `test/plan-marshall/` — D5, and "
        "D2's fidelity check\n"
        '- HYPOTHESIS: **~391 files across `test/` and `marketplace/bundles/`** — '
        "D7's final sweep (verify-at-outline). ⛔ **The widest surface in the plan**\n"
    ),
    'PLAN-145.md': (
        '# PLAN-145\n\n## Expected Surface\n\n'
        '- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/scripts/'
        'effort_presets.py` — D2\n'
        "- OBSERVED: the tests for this plan's **own** production changes, under "
        '`test/plan-marshall/` in the directory mirroring each changed skill. '
        '⚠️ **Only where a D2 seam requires its own test** — this plan does not '
        'otherwise edit `test/**`\n'
    ),
    'PLAN-120.md': (
        '# PLAN-120\n\n## Expected Surface\n\n'
        '- OBSERVED: `test/pm-plugin-development/` — the most likely home for this '
        "checker's tests. ⚠️ **A lead, not a decision**\n"
        "- OBSERVED: that script's tests, under `test/` — `pyproject.toml` sets "
        '`testpaths = ["test"]` and `python_files = ["test_*.py"]`, so a module '
        'outside that tree is never collected\n'
    ),
    'PLAN-130.md': (
        '# PLAN-130\n\n## Expected Surface\n\n'
        "- OBSERVED: `test/` — ⛔ **the whole tree.** The rule's 205 findings do not "
        "respect slice boundaries, so this plan's surface is the test tree entire, and "
        'it pairs with no other `test/`-editing plan\n'
    ),
    'PLAN-135.md': (
        '# PLAN-135\n\n## Expected Surface\n\n'
        "- OBSERVED: `test/` — ⛔ **the whole tree.** The rule's 110 findings do not "
        "respect slice boundaries, so this plan's surface is the test tree entire, and "
        'it pairs with no other `test/`-editing plan\n'
    ),
    'PLAN-160.md': (
        '# PLAN-160\n\n## Expected Surface\n\n'
        '- HYPOTHESIS: guards and controls across `test/**` carrying a cross-slice path '
        "literal — **R1's output** (verify-at-outline)\n"
        '- HYPOTHESIS: constant name/path lists across `test/**` mirroring a live '
        "source — **R3's output** (verify-at-outline)\n"
        '- HYPOTHESIS: `monkeypatch.delitem` / `delenv` sites with conditional teardown '
        "across `test/**` — **R4's output** (verify-at-outline)\n"
    ),
}


@pytest.fixture
def oracle(repo: Path, plans: Path):
    for name, body in _ORACLE_CORPUS.items():
        write_spec(plans, name, body)
    return {claim.plan_id: claim for claim in spec_parser.classify_corpus(plans, repo)}


def test_the_oracle_corpus_is_fully_enumerated(oracle) -> None:
    """Guards the rows below against a vacuous pass over a corpus that lost a spec."""
    assert sorted(oracle) == [
        'PLAN-105',
        'PLAN-120',
        'PLAN-130',
        'PLAN-135',
        'PLAN-145',
        'PLAN-160',
    ]


@pytest.mark.parametrize(
    ('plan_id', 'path', 'occurrences'),
    [
        ('PLAN-105', 'test/', 1),
        ('PLAN-160', 'test/**', 3),
        ('PLAN-120', 'test/', 1),
        ('PLAN-105', 'test/plan-marshall/', 1),
        ('PLAN-145', 'test/plan-marshall/', 1),
    ],
    ids=[
        'plan_105_lead_marker',
        'plan_160_lead_marker',
        'plan_120_collection_constraint',
        'plan_105_cross_plan_reference',
        'plan_145_hedged_claim',
    ],
)
def test_the_oracle_rows_resolve_to_leads(oracle, plan_id: str, path: str, occurrences: int) -> None:
    """Each live-corpus row, by name, with the rule that resolves it in the id."""
    rows = [entry for entry in oracle[plan_id].claimed if entry.path == path]

    assert len(rows) == occurrences, f'{plan_id} resolved {len(rows)} {path!r} entries'
    assert [entry.shape for entry in rows] == [spec_parser.SHAPE_LEAD] * occurrences


#: The corpus's whole-tree declarations, enumerated by spec. Both rows assert
#: the SAME contract over DIFFERENT corpus members — the family is a roll-call of
#: the specs the rules must leave alone, not two distinct contracts — so each id
#: names its spec, and the ids come off this list rather than a parallel one.
_WHOLE_TREE_DECLARATION_SPECS = ['PLAN-130', 'PLAN-135']


@pytest.mark.parametrize('plan_id', _WHOLE_TREE_DECLARATION_SPECS, ids=_WHOLE_TREE_DECLARATION_SPECS)
def test_the_whole_tree_declarations_survive_as_claims(oracle, plan_id: str) -> None:
    """The negative control both rules are measured against.

    Every whole-tree declaration in the corpus is enumerated, not sampled: these
    plans cross the whole partition by construction, neither marker matches their
    wording, so their ``test/`` entries stay claims and the specs stay
    ``declarative``.
    """
    rows = [entry for entry in oracle[plan_id].claimed if entry.path == 'test/']

    assert [entry.shape for entry in rows] == [spec_parser.SHAPE_CLAIM]
    assert oracle[plan_id].spec_class == spec_parser.CLASS_DECLARATIVE


def test_no_oracle_spec_loses_an_entry_to_its_shape(oracle) -> None:
    """Additivity across the whole oracle corpus, not just one fixture."""
    resolved = {plan_id: paths(claim.claimed) for plan_id, claim in oracle.items()}

    assert resolved['PLAN-105'] == {
        'test/pm-plugin-development/plugin-doctor/',
        'test/plan-marshall/',
        'test/',
        'marketplace/bundles/',
    }
    assert resolved['PLAN-120'] == {'test/pm-plugin-development/', 'test/'}
    assert resolved['PLAN-130'] == {'test/'}
    assert resolved['PLAN-145'] == {
        'marketplace/bundles/plan-marshall/skills/plan-marshall/scripts/effort_presets.py',
        'test/plan-marshall/',
    }
    assert resolved['PLAN-160'] == {'test/**'}


# --- exclusions --------------------------------------------------------------


def test_excluding_keyword_separates_claimed_from_excluded(repo: Path, plans: Path) -> None:
    body = '# PLAN-110\n\n## Expected Surface\n\n- Adds `test/gamma/**` excluding `test/gamma/legacy/`\n'

    claim = claim_for(plans, repo, 'PLAN-110.md', body)

    assert paths(claim.claimed) == {'test/gamma/**'}
    assert paths(claim.excluded) == {'test/gamma/legacy/'}


def test_excluding_after_the_em_dash_is_still_an_exclusion(repo: Path, plans: Path) -> None:
    body = '# PLAN-111\n\n## Expected Surface\n\n- Adds `test/gamma/**` — excluding `test/gamma/legacy/`\n'

    claim = claim_for(plans, repo, 'PLAN-111.md', body)

    assert paths(claim.claimed) == {'test/gamma/**'}
    assert paths(claim.excluded) == {'test/gamma/legacy/'}


def test_trailing_commentary_without_the_keyword_claims_nothing(repo: Path, plans: Path) -> None:
    body = (
        '# PLAN-112\n\n## Expected Surface\n\n'
        '- Adds `test/gamma/**` — because `test/other/test_z.py` already covers it\n'
    )

    claim = claim_for(plans, repo, 'PLAN-112.md', body)

    assert paths(claim.claimed) == {'test/gamma/**'}
    assert 'test/other/test_z.py' not in paths(claim.excluded)


def test_negative_bullet_records_its_paths_as_excluded(repo: Path, plans: Path) -> None:
    body = '# PLAN-113\n\n## Expected Surface\n\n- Adds `test/alpha/test_one.py`\n- No changes to `test/epsilon/`\n'

    claim = claim_for(plans, repo, 'PLAN-113.md', body)

    assert paths(claim.claimed) == {'test/alpha/test_one.py'}
    assert paths(claim.excluded) == {'test/epsilon/'}


def test_out_of_scope_section_entries_are_excluded(repo: Path, plans: Path) -> None:
    body = (
        '# PLAN-114\n\n## Expected Surface\n\n- Adds `test/alpha/test_one.py`\n\n## Out of Scope\n\n- `test/zeta/**`\n'
    )

    claim = claim_for(plans, repo, 'PLAN-114.md', body)

    assert paths(claim.claimed) == {'test/alpha/test_one.py'}
    assert paths(claim.excluded) == {'test/zeta/**'}


# --- the three-class verdict -------------------------------------------------


def test_spec_resolving_to_paths_is_declarative(shapes_claim) -> None:
    assert shapes_claim.spec_class == spec_parser.CLASS_DECLARATIVE
    assert 'test/alpha/' in shapes_claim.evidence or shapes_claim.evidence.startswith('6')


def test_declarative_evidence_names_the_resolved_count(shapes_claim) -> None:
    assert str(len(shapes_claim.claimed)) in shapes_claim.evidence


def test_explicitly_derived_surface_is_classified_derived(repo: Path, plans: Path) -> None:
    body = (
        '# PLAN-140\n\n## Expected Surface\n\n'
        "- **DERIVED** — this plan's surface is the union of what PLAN-138 and "
        'PLAN-139 claim, minus what they land.\n'
    )

    claim = claim_for(plans, repo, 'PLAN-140.md', body)

    assert claim.spec_class == spec_parser.CLASS_DERIVED
    assert 'DERIVED' in claim.evidence


def test_derived_marker_outranks_resolved_paths(repo: Path, plans: Path) -> None:
    body = (
        '# PLAN-141\n\n## Expected Surface\n\n'
        '- **DERIVED** from the sibling plans.\n'
        '- Provisionally `test/alpha/test_one.py`\n'
    )

    claim = claim_for(plans, repo, 'PLAN-141.md', body)

    assert claim.spec_class == spec_parser.CLASS_DERIVED


def test_lowercase_rederive_prose_is_not_a_derived_marker(repo: Path, plans: Path) -> None:
    body = (
        '# PLAN-142\n\n## Expected Surface\n\n'
        '- Adds `test/alpha/test_one.py` — re-derive the list when the corpus grows.\n'
    )

    claim = claim_for(plans, repo, 'PLAN-142.md', body)

    assert claim.spec_class == spec_parser.CLASS_DECLARATIVE


def test_surface_naming_no_resolvable_path_is_prose(repo: Path, plans: Path) -> None:
    body = '# PLAN-150\n\n## Expected Surface\n\nThis plan revises documentation prose only and names no test entry.\n'

    claim = claim_for(plans, repo, 'PLAN-150.md', body)

    assert claim.spec_class == spec_parser.CLASS_PROSE
    assert claim.claimed == ()


def test_prose_class_survives_an_unresolvable_backticked_span(repo: Path, plans: Path) -> None:
    body = '# PLAN-151\n\n## Expected Surface\n\n- Touches `monkeypatch.delitem` behaviour only.\n'

    claim = claim_for(plans, repo, 'PLAN-151.md', body)

    assert claim.spec_class == spec_parser.CLASS_PROSE


# --- the halt ----------------------------------------------------------------


def test_spec_without_the_section_halts_naming_the_spec(repo: Path, plans: Path) -> None:
    body = '# PLAN-300\n\n## Summary\n\nNo surface section is present.\n'
    path = write_spec(plans, 'PLAN-300.md', body)

    with pytest.raises(spec_parser.UnclassifiableSpecError) as raised:
        spec_parser.classify_spec(path, repo)

    assert raised.value.spec == 'PLAN-300.md'
    assert 'Expected Surface' in raised.value.reason


def test_unreadable_spec_halts_rather_than_defaulting(repo: Path, plans: Path) -> None:
    unreadable = plans / 'PLAN-301.md'
    unreadable.mkdir()

    with pytest.raises(spec_parser.UnclassifiableSpecError) as raised:
        spec_parser.classify_spec(unreadable, repo)

    assert raised.value.spec == 'PLAN-301.md'
    assert 'unreadable' in raised.value.reason


def test_corpus_run_halts_on_an_unclassifiable_member(repo: Path, plans: Path) -> None:
    write_spec(plans, 'PLAN-100.md', SHAPES_SPEC)
    write_spec(plans, 'PLAN-300.md', '# PLAN-300\n\n## Summary\n\nNo surface section.\n')

    with pytest.raises(spec_parser.UnclassifiableSpecError):
        spec_parser.classify_corpus(plans, repo)


# --- corpus enumeration ------------------------------------------------------


def test_corpus_is_enumerated_by_glob_in_filename_order(repo: Path, plans: Path) -> None:
    write_spec(plans, 'PLAN-102.md', SHAPES_SPEC.replace('PLAN-100', 'PLAN-102'))
    write_spec(plans, 'PLAN-101.md', SHAPES_SPEC.replace('PLAN-100', 'PLAN-101'))

    claims = spec_parser.classify_corpus(plans, repo)

    assert [claim.plan_id for claim in claims] == ['PLAN-101', 'PLAN-102']


def test_spec_added_to_the_corpus_is_picked_up_without_editing_the_module(repo: Path, plans: Path) -> None:
    write_spec(plans, 'PLAN-101.md', SHAPES_SPEC.replace('PLAN-100', 'PLAN-101'))
    before = spec_parser.classify_corpus(plans, repo)

    write_spec(plans, 'PLAN-102.md', SHAPES_SPEC.replace('PLAN-100', 'PLAN-102'))
    after = spec_parser.classify_corpus(plans, repo)

    assert [claim.plan_id for claim in before] == ['PLAN-101']
    assert [claim.plan_id for claim in after] == ['PLAN-101', 'PLAN-102']


def test_non_spec_files_are_not_enumerated(repo: Path, plans: Path) -> None:
    write_spec(plans, 'PLAN-101.md', SHAPES_SPEC.replace('PLAN-100', 'PLAN-101'))
    write_spec(plans, 'README.md', '# Not a spec\n')
    write_spec(plans, 'NOTES-1.md', '# Not a spec\n')

    claims = spec_parser.classify_corpus(plans, repo)

    assert [claim.spec for claim in claims] == ['PLAN-101.md']


def test_empty_corpus_yields_no_claims(repo: Path, plans: Path) -> None:
    assert spec_parser.classify_corpus(plans, repo) == []


def test_classification_writes_nothing_to_the_corpus(repo: Path, plans: Path) -> None:
    write_spec(plans, 'PLAN-101.md', SHAPES_SPEC.replace('PLAN-100', 'PLAN-101'))
    before = {path.name: path.read_bytes() for path in sorted(plans.iterdir())}

    spec_parser.classify_corpus(plans, repo)

    after = {path.name: path.read_bytes() for path in sorted(plans.iterdir())}
    assert after == before


# --- machine reads: dependencies, deliverable count, intent -------------------


def _machine_spec(dependencies: str, deliverables: str, surface: str = '- Adds `test/alpha/`') -> str:
    return (
        '# PLAN-100\n\n'
        '## Deliverables\n\n'
        f'{deliverables}\n\n'
        '## Expected Surface\n\n'
        f'{surface}\n\n'
        '## Dependencies and Sequencing\n\n'
        f'{dependencies}\n'
    )


@pytest.mark.parametrize(
    ('line', 'ids', 'status'),
    [
        ('- Depends on: PLAN-195', ('PLAN-195',), spec_parser.DEPENDENCY_PARSED),
        ('- Depends on: PLAN-195, PLAN-196', ('PLAN-195', 'PLAN-196'), spec_parser.DEPENDENCY_PARSED),
        ('- **Depends on:** PLAN-195', ('PLAN-195',), spec_parser.DEPENDENCY_PARSED),
        ('- Depends on — PLAN-195', ('PLAN-195',), spec_parser.DEPENDENCY_PARSED),
        ('- Depends on - PLAN-195', ('PLAN-195',), spec_parser.DEPENDENCY_PARSED),
        ('- Depends on/PLAN-195', (), spec_parser.DEPENDENCY_UNREADABLE),
        ('- **Depends on:**', (), spec_parser.DEPENDENCY_UNREADABLE),
        ('- **Depends on: none**', (), spec_parser.DEPENDENCY_NONE),
        ('- **Depends on: PLAN-195**', ('PLAN-195',), spec_parser.DEPENDENCY_PARSED),
        ('- Depends on: none', (), spec_parser.DEPENDENCY_NONE),
        ('- Depends on: none.', (), spec_parser.DEPENDENCY_NONE),
        ('- Depends on:', (), spec_parser.DEPENDENCY_UNREADABLE),
        ('- Depends on: version two please', (), spec_parser.DEPENDENCY_UNREADABLE),
        ('- Depends on: none, PLAN-195', (), spec_parser.DEPENDENCY_UNREADABLE),
        ('- Depends on: PLAN-195, migration-v2', (), spec_parser.DEPENDENCY_UNREADABLE),
        ('- Depends on: ABC-12', ('ABC-12',), spec_parser.DEPENDENCY_PARSED),
        ('- **           Depends on:** PLAN-195', ('PLAN-195',), spec_parser.DEPENDENCY_PARSED),
        ('- [x] Depends on: PLAN-195', ('PLAN-195',), spec_parser.DEPENDENCY_PARSED),
        ('- ⛔ **Depends on: none**', (), spec_parser.DEPENDENCY_NONE),
        ('- <strong>Depends on:</strong> PLAN-195', ('PLAN-195',), spec_parser.DEPENDENCY_PARSED),
        ('- Overlaps with: PLAN-195', (), spec_parser.DEPENDENCY_ABSENT),
    ],
    ids=[
        'one-id',
        'two-ids',
        'emphasis-wrapped',
        'em-dash',
        'dash',
        'no-separator',
        'emphasis-wrapped-empty',
        'emphasis-wrapped-none',
        'emphasis-wrapped-id',
        'none',
        'none-trailing-period',
        'empty-value',
        'no-parseable-id',
        'none-beside-id',
        'partial-parse',
        'bare-id',
        'emphasis-long-prefix',
        'task-checked',
        'notice-decorated-none',
        'html-wrapped',
        'no-depends-bullet',
    ],
)
def test_dependency_bullet_resolves_with_a_status(
    repo: Path, plans: Path, line: str, ids: tuple[str, ...], status: str
) -> None:
    claim = claim_for(plans, repo, 'PLAN-100.md', _machine_spec(line, '1. first'))

    assert claim.dependencies == ids
    assert claim.dependency_status == status


def test_missing_dependencies_section_is_absent(repo: Path, plans: Path) -> None:
    body = '# PLAN-100\n\n## Expected Surface\n\n- Adds `test/alpha/`\n'
    claim = claim_for(plans, repo, 'PLAN-100.md', body)

    assert claim.dependency_status == spec_parser.DEPENDENCY_ABSENT
    assert claim.dependencies == ()


@pytest.mark.parametrize(
    'body',
    [
        '# PLAN-100\n\n## Deliverables\n\n1. first\n\n## Dependencies\n\n- Depends on: PLAN-195\n',
        '# PLAN-100\n\n## Deliverables\n\n1. first\n\n## Sequencing\n\n- Depends on: PLAN-195\n',
        '# PLAN-100\n\n## Dependencies and Sequencing\n\n### Notes\n\n- Depends on: PLAN-195\n',
        '# PLAN-100\n\n## Dependencies and Sequencing\n\n**Depends on:** PLAN-195\n',
        '# PLAN-100\n\n**Depends on:** PLAN-195\n',
        '# PLAN-100\n\n## Dependencies\n\n1. Depends on: PLAN-195\n',
        '# PLAN-100\n\n## Dependencies and Sequencing\n\n1. Depends on: PLAN-195\n',
        '# PLAN-100\n\n## Dependencies and Sequencing\n\n- Note: see below\n  Depends on: PLAN-195\n',
        '# PLAN-100\n\n## Dependencies and Sequencing\n\n- ⛔ **Depends on PLAN-195**\n',
        '# PLAN-100\n\n- parent item\n    Depends on: PLAN-195\n',
        '# PLAN-100\n\n## Dependencies\n\nDepends on\n',
        '# PLAN-100\n\n## Dependencies\n\n- ⛔ **Depends on: none**\n',
        '# PLAN-100\n\n## Dependencies\n\nDepends on `PLAN-195` before implementation.\n',
        '# PLAN-100\n\n## Dependencies and Sequencing\n\n- Prerequisite: Depends on: PLAN-195\n',
    ],
    ids=[
        'other-heading',
        'sequencing-heading',
        'subheading',
        'bold-paragraph',
        'bold-paragraph-no-section',
        'ordered-other-heading',
        'ordered-canonical',
        'continuation-without-blank',
        'notice-marker',
        'indented-continuation',
        'incomplete-bare',
        'notice-decorated-other-heading',
        'backticked-value',
        'embedded-canonical',
    ],
)
def test_a_declaration_the_canonical_read_did_not_see_is_never_absent(plans: Path, body: str) -> None:
    # A declaration the reader did not resolve must be read into plan ids or
    # reported unreadable — never absent, which would admit a spec whose
    # dependency has not shipped (ADR-019).
    facts = spec_parser.read_spec_facts(write_spec(plans, 'PLAN-100.md', body))

    assert facts.dependency_status in (spec_parser.DEPENDENCY_PARSED, spec_parser.DEPENDENCY_UNREADABLE)
    assert facts.dependency_status != spec_parser.DEPENDENCY_ABSENT


def test_no_depends_on_text_anywhere_still_reads_absent(plans: Path) -> None:
    body = '# PLAN-100\n\n## Dependencies\n\nNothing is declared here.\n'
    facts = spec_parser.read_spec_facts(write_spec(plans, 'PLAN-100.md', body))

    assert facts.dependency_status == spec_parser.DEPENDENCY_ABSENT


@pytest.mark.parametrize(
    'overview',
    [
        'Depends on the existing public API; no other plan must land first.',
        '`Depends on: PLAN-195` describes the field syntax.',
        '``Depends on: PLAN-195`` describes the field syntax.',
        'Depends on the UTF-8 decoder.',
    ],
    ids=['prose-words', 'inline-code-example', 'double-backtick-example', 'external-reference'],
)
def test_prose_starting_with_depends_on_is_not_a_declaration(plans: Path, overview: str) -> None:
    # A sentence beginning "Depends on" that names no separator and no
    # PLAN-prefixed id is prose; it must not turn an otherwise valid `none` spec
    # indeterminate. Inline-code examples and bare external references (UTF-8)
    # are the two shapes prose takes.
    body = f'# PLAN-100\n\n## Overview\n\n{overview}\n\n## Dependencies and Sequencing\n\n- Depends on: none\n'
    facts = spec_parser.read_spec_facts(write_spec(plans, 'PLAN-100.md', body))

    assert facts.dependency_status == spec_parser.DEPENDENCY_NONE


def test_a_canonical_bullet_beside_a_stray_declaration_is_unreadable(plans: Path) -> None:
    # Two declarations the reader cannot reconcile: the canonical one says none,
    # the stray one names a plan. Fail closed rather than honour one of them.
    body = (
        '# PLAN-100\n\n'
        '## Deliverables\n\n1. first\n\n'
        '## Dependencies and Sequencing\n\n- Depends on: none\n\n'
        '## Sequencing\n\n- Depends on: PLAN-195\n'
    )
    facts = spec_parser.read_spec_facts(write_spec(plans, 'PLAN-100.md', body))

    assert facts.dependency_status == spec_parser.DEPENDENCY_UNREADABLE


@pytest.mark.parametrize(
    ('deliverables', 'count', 'status'),
    [
        ('1. first\n2. second', 2, spec_parser.DELIVERABLE_PARSED),
        ('1) first', 1, spec_parser.DELIVERABLE_PARSED),
        ('', 0, spec_parser.DELIVERABLE_EMPTY),
        ('A prose paragraph, not a numbered list.', 0, spec_parser.DELIVERABLE_UNREADABLE),
        ('| a | b |\n|---|---|\n| 1 | 2 |', 0, spec_parser.DELIVERABLE_UNREADABLE),
    ],
    ids=['two-numbered', 'paren-marker', 'empty-section', 'prose', 'table'],
)
def test_deliverable_count_resolves_with_a_status(
    repo: Path, plans: Path, deliverables: str, count: int, status: str
) -> None:
    claim = claim_for(plans, repo, 'PLAN-100.md', _machine_spec('- Depends on: none', deliverables))

    assert claim.deliverable_count == count
    assert claim.deliverable_status == status


def test_missing_deliverables_section_is_absent(repo: Path, plans: Path) -> None:
    body = '# PLAN-100\n\n## Expected Surface\n\n- Adds `test/alpha/`\n'
    claim = claim_for(plans, repo, 'PLAN-100.md', body)

    assert claim.deliverable_status == spec_parser.DELIVERABLE_ABSENT
    assert claim.deliverable_count == 0


def test_numbered_items_inside_a_fence_do_not_count(repo: Path, plans: Path) -> None:
    deliverables = '1. real\n\n```text\n2. example only\n```\n'
    claim = claim_for(plans, repo, 'PLAN-100.md', _machine_spec('- Depends on: none', deliverables))

    assert claim.deliverable_count == 1
    assert claim.deliverable_status == spec_parser.DELIVERABLE_PARSED


def test_nested_numbered_items_do_not_count_as_deliverables(repo: Path, plans: Path) -> None:
    deliverables = '1. first\n   1. nested child\n2. second\n'
    claim = claim_for(plans, repo, 'PLAN-100.md', _machine_spec('- Depends on: none', deliverables))

    assert claim.deliverable_count == 2
    assert claim.deliverable_status == spec_parser.DELIVERABLE_PARSED


def test_unmarked_surface_entry_is_rewrite(repo: Path, plans: Path) -> None:
    claim = claim_for(
        plans,
        repo,
        'PLAN-100.md',
        _machine_spec('- Depends on: none', '1. first', '- OBSERVED: `marketplace/bundles/demo/SKILL.md`'),
    )

    assert claim.claimed[0].intent == spec_parser.INTENT_REWRITE


def test_append_marker_marks_every_entry_of_its_bullet(repo: Path, plans: Path) -> None:
    claim = claim_for(
        plans,
        repo,
        'PLAN-100.md',
        _machine_spec(
            '- Depends on: none',
            '1. first',
            '- OBSERVED: `marketplace/bundles/demo/SKILL.md`, `marketplace/bundles/demo/README.md` [append]',
        ),
    )

    assert {(entry.path, entry.intent) for entry in claim.claimed} == {
        ('marketplace/bundles/demo/SKILL.md', spec_parser.INTENT_APPEND),
        ('marketplace/bundles/demo/README.md', spec_parser.INTENT_APPEND),
    }


def test_append_marker_is_case_insensitive(repo: Path, plans: Path) -> None:
    claim = claim_for(
        plans,
        repo,
        'PLAN-100.md',
        _machine_spec('- Depends on: none', '1. first', '- OBSERVED: `marketplace/bundles/demo/SKILL.md` [APPEND]'),
    )

    assert claim.claimed[0].intent == spec_parser.INTENT_APPEND


def test_append_marker_in_commentary_does_not_flip_a_rewrite(repo: Path, plans: Path) -> None:
    claim = claim_for(
        plans,
        repo,
        'PLAN-100.md',
        _machine_spec(
            '- Depends on: none',
            '1. first',
            '- OBSERVED: `marketplace/bundles/demo/SKILL.md` — remove the old [append] marker',
        ),
    )

    assert claim.claimed[0].intent == spec_parser.INTENT_REWRITE


def test_a_deliverable_list_that_restarts_at_a_lower_indent_is_unreadable(repo: Path, plans: Path) -> None:
    claim = claim_for(plans, repo, 'PLAN-100.md', _machine_spec('- Depends on: none', '  1. first\n2. second'))

    assert claim.deliverable_status == spec_parser.DELIVERABLE_UNREADABLE


def test_intent_weights_cover_the_four_pairings() -> None:
    weights = spec_parser.INTENT_WEIGHTS
    rewrite = spec_parser.INTENT_REWRITE
    append = spec_parser.INTENT_APPEND

    assert weights[(rewrite, rewrite)] == 1.0
    assert weights[(rewrite, append)] == 1.0
    assert weights[(append, rewrite)] == 1.0
    assert weights[(append, append)] == 0.5


def test_read_spec_facts_works_without_an_expected_surface(repo: Path, plans: Path) -> None:
    path = write_spec(
        plans,
        'PLAN-100.md',
        '# PLAN-100\n\n## Deliverables\n\n1. first\n\n## Dependencies and Sequencing\n\n- Depends on: PLAN-099\n',
    )

    facts = spec_parser.read_spec_facts(path)

    assert facts.deliverable_count == 1
    assert facts.dependencies == ('PLAN-099',)


def test_read_spec_facts_reports_unreadable_for_a_missing_file(tmp_path: Path) -> None:
    facts = spec_parser.read_spec_facts(tmp_path / 'missing.md')

    assert facts.dependency_status == spec_parser.DEPENDENCY_UNREADABLE
    assert facts.deliverable_status == spec_parser.DELIVERABLE_UNREADABLE
