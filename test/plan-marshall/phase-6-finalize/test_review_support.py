#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for ``phase-6-finalize/scripts/review_support.py`` and its two internal modules.

Attribution and domains run against a REAL temporary git repository: the realized
footprint, the branch commit list and the delta-round tree difference are all
computed by git. Only three seams are substituted — the plan-context worktree
resolver, the change-ledger reader and the marshal.json loader — plus the status
document the delta round's verdict-currency lookup reads. Validation runs on real
verdict files over a real outline written into the sandboxed plan directory.

Each behaviour is pinned by a matched pair: the input that should produce a finding
and the nearest input that should not.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import _criteria_snapshot as _snap
import _review_support_attribution as _attr
import _review_support_validate as _val
import _status_core
import pytest
import review_support
from toon_parser import parse_toon

PLAN_ID = 'review-support-plan'
STEP = 'functional-review'
TITLES = {1: 'Add the parser', 2: 'Document the parser'}
CRITERIA = {1: ['parser accepts input', 'parser rejects garbage'], 2: ['usage documented']}
PY_FILES = {
    1: [('src/parser.py', 'write-new'), ('test/test_parser.py', 'write-new'), ('README.md', 'read')],
    2: [('doc/parser.md', 'write-replace')],
}
JAVA_FILES = {
    1: [
        ('src/main/java/Parser.java', 'write-new'),
        ('src/test/java/ParserTest.java', 'write-new'),
        ('README.md', 'read'),
    ],
    2: [('doc/parser.md', 'write-replace')],
}
SKILL_DOMAINS = {
    'python': {'file_globs': ['**/*.py']},
    'documentation': {'file_globs': ['**/*.md']},
    'java': {'file_globs': ['**/*.java']},
    'system': {'file_globs': ['**']},
}


def _outline(files: dict[int, list[tuple[str, str]]], criteria_by_number: dict[int, list[str]] = CRITERIA) -> str:
    blocks = []
    for number, entries in files.items():
        affected = '\n'.join(f'- `{path}` ({intent})' for path, intent in entries)
        criteria = '\n'.join(f'- {text}' for text in criteria_by_number[number])
        blocks.append(
            f'### {number}. {TITLES[number]}\n\n**Affected files:**\n{affected}\n\n**Success Criteria:**\n{criteria}\n'
        )
    return '# Solution: review support\n\n## Summary\n\nFixture plan.\n\n## Deliverables\n\n' + '\n'.join(blocks)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


class Env:
    """One sandboxed plan plus the git repository its worktree resolves to."""

    def __init__(self, plan_context: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.plan_context, self.tmp_path, self.monkeypatch = plan_context, tmp_path, monkeypatch
        self.ledger: list[dict[str, Any]] = []
        self.worktree: Path = tmp_path
        monkeypatch.setattr(_attr, 'read_entries', lambda *_a, **_k: list(self.ledger))
        monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: self.worktree)
        monkeypatch.setattr(_attr, 'load_config', lambda *_a, **_k: {'skill_domains': SKILL_DOMAINS})

    def plan(
        self,
        files: dict[int, list[tuple[str, str]]] = PY_FILES,
        plan_id: str = PLAN_ID,
        criteria: dict[int, list[str]] = CRITERIA,
        **refs: Any,
    ) -> None:
        plan_dir = self.plan_context.plan_dir_for(plan_id)
        (plan_dir / _attr.SOLUTION_FILE).write_text(_outline(files, criteria), encoding='utf-8')
        (plan_dir / 'references.json').write_text(json.dumps({'base_branch': 'main', **refs}), encoding='utf-8')

    def repo(self, name: str = 'repo') -> str:
        """A repository on ``feature`` branched from a one-commit ``main``; returns the base SHA."""
        self.worktree = self.tmp_path / name
        self.worktree.mkdir()
        for args in (('init', '--quiet'), ('symbolic-ref', 'HEAD', 'refs/heads/main')):
            _git(self.worktree, *args)
        for key, value in (('user.email', 't@example.invalid'), ('user.name', 'T'), ('commit.gpgsign', 'false')):
            _git(self.worktree, 'config', key, value)
        base = self.commit({'README.md': 'readme\n'})
        _git(self.worktree, 'checkout', '--quiet', '-b', 'feature')
        return base

    def commit(self, files: dict[str, str]) -> str:
        for relative, body in files.items():
            target = self.worktree / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding='utf-8')
            _git(self.worktree, 'add', relative)
        _git(self.worktree, 'commit', '--quiet', '-m', 'commit')
        return _git(self.worktree, 'rev-parse', 'HEAD')

    def anchor(self, head: str | None) -> None:
        """Record ``head`` as the delta step's completion anchor (``None``: never fired)."""
        steps = {} if head is None else {STEP: {'outcome': 'done', 'display_detail': 'ok', 'head_at_completion': head}}
        status = {'title': 'fixture', 'metadata': {'phase_steps': {'6-finalize': steps}}}
        self.monkeypatch.setattr(_status_core, 'read_status', lambda _plan_id: status)

    def status(self, **metadata: Any) -> None:
        """Write the plan's status record — the store the accepted-scope set lives in."""
        path = self.plan_context.plan_dir_for(PLAN_ID) / _snap.STATUS_FILE
        path.write_text(json.dumps({'title': 'fixture', 'phases': [], 'metadata': metadata}), encoding='utf-8')

    def write(self, name: str, payload: dict[str, Any]) -> str:
        path = self.tmp_path / name
        path.write_text(json.dumps(payload), encoding='utf-8')
        return str(path)


@pytest.fixture(autouse=True)
def _neutral_test_integrity(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the validator's own test-integrity leg out of this module's fixtures.

    These tests grade verdicts, not the branch's test diff. A plan without a
    worktree is graded against the main checkout's diff, and the checkout this
    suite runs in carries the branch under test — so the leg is neutralized at the
    fixture. Its own behaviour is covered by ``test_lb105_test_integrity_d1``.
    """
    monkeypatch.setattr(
        review_support,
        'compute_test_integrity',
        lambda *_args, **_kwargs: {'status': 'success', 'findings': []},
    )


@pytest.fixture
def env(plan_context: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Env:
    return Env(plan_context, tmp_path, monkeypatch)


def _change_row(deliverable: Any, sha: str, paths: list[str]) -> dict[str, Any]:
    return {'kind': _attr.KIND_CHANGE, 'deliverable_id': deliverable, 'commit_sha': sha, 'changed_paths': paths}


def _criteria(number: int, evidence: bool = True) -> list[dict[str, Any]]:
    return [
        {'criterion': text, 'status': 'met', 'evidence': [f'src/parser.py:{index}'] if evidence else []}
        for index, text in enumerate(CRITERIA[number], start=1)
    ]


def _functional(**overrides: Any) -> dict[str, Any]:
    verdict: dict[str, Any] = {
        'deliverables': [
            {'number': 1, 'verdict': 'met', 'criteria': _criteria(1)},
            {'number': 2, 'verdict': 'met', 'criteria': _criteria(2)},
        ],
        'unrequested_changes': [],
        'self_reports': [],
        'files_read': ['src/parser.py', 'doc/parser.md'],
    }
    verdict.update(overrides)
    return verdict


def _code_finding(**overrides: Any) -> dict[str, Any]:
    finding = {
        'rule': {'form': 'pack_rule', 'ref': 'python.R1'},
        'location': 'src/parser.py:12',
        'failure_scenario': 'an empty input returns the previous parse',
        'failure_class': 'wrong_result',
        'fix_kind': 'correction',
        'title': 'stale parse returned',
    }
    finding.update(overrides)
    return finding


ACCEPT = {'grading_supported': True, 'may_close': True, 'reason': 'grading holds'}


def _validate(env: Env, verdict: dict[str, Any], kind: str = 'functional', verifier: dict | None = None) -> dict:
    verifier_file = env.write('verifier.json', verifier) if verifier is not None else None
    return review_support.run_validate(PLAN_ID, kind, env.write('verdict.json', verdict), verifier_file)


# --- request D2: a criterion without evidence is unevidenced -------------------------------


def test_met_criterion_without_evidence_is_rewritten_unevidenced_and_blocks(env: Env) -> None:
    env.plan()
    verdict = _functional()
    verdict['deliverables'][0]['criteria'][0]['evidence'] = []

    payload = _validate(env, verdict)

    assert payload['valid'] is True
    assert payload['rewrites'] == [{'deliverable': 1, 'criterion': 1, 'from': 'met', 'to': 'unevidenced'}]
    assert [(f['kind'], f['ref'], f['severity'], f['fix_kind']) for f in payload['findings']] == [
        ('unevidenced_criterion', 'D1.C1', 'blocking', 'implementation')
    ]
    assert payload['facts']['criteria_unevidenced'] == 1


def test_evidenced_criteria_produce_no_rewrite_and_no_finding(env: Env) -> None:
    env.plan()

    payload = _validate(env, _functional())

    assert payload['rewrites'] == []
    assert payload['findings'] == []
    assert payload['facts']['criteria_unevidenced'] == 0
    assert payload['facts']['criteria_checked'] == 3


@pytest.mark.parametrize('verdict', ['met', 'met_with_residuals'])
def test_delivered_verdict_without_any_criterion_row_is_invalid_when_the_outline_has_none(
    env: Env, verdict: str
) -> None:
    """With no parsed outline criterion the row-count check is vacuous, so an empty list must not pass."""
    env.plan(criteria={1: CRITERIA[1], 2: []})
    row: dict[str, Any] = {'number': 2, 'verdict': verdict, 'criteria': []}
    if verdict == 'met_with_residuals':
        row['residuals'] = [{'description': 'example missing', 'consequential': False}]
    verdict_doc = _functional()
    verdict_doc['deliverables'][1] = row

    payload = _validate(env, verdict_doc)

    assert payload['valid'] is False
    assert f'deliverable 2: a {verdict} deliverable evaluates no success criterion' in payload['errors']
    assert [finding['kind'] for finding in payload['findings']] == (
        ['residual'] if verdict == 'met_with_residuals' else []
    )
    assert not {'facts', 'loop_back_target'} & set(payload)


def test_evidenced_criterion_row_satisfies_a_criteria_less_deliverable(env: Env) -> None:
    env.plan(criteria={1: CRITERIA[1], 2: []})
    verdict_doc = _functional()
    verdict_doc['deliverables'][1]['criteria'] = [
        {'criterion': 'usage documented', 'status': 'met', 'evidence': ['doc/parser.md:1']}
    ]

    payload = _validate(env, verdict_doc)

    assert payload['valid'] is True
    assert payload['errors'] == []
    assert payload['facts']['criteria_checked'] == 3


# --- request D3: unrequested changes and false self-reports --------------------------------


def test_undeclared_footprint_file_is_an_unrequested_candidate_and_declared_files_are_not(env: Env) -> None:
    env.plan()
    env.repo()
    env.commit(
        {'src/parser.py': 'p\n', 'test/test_parser.py': 't\n', 'doc/parser.md': 'd\n', 'scripts/extra.sh': 'x\n'}
    )

    payload = _attr.compute_attribution(PLAN_ID, None)

    assert payload['footprint_source'] == _attr.FOOTPRINT_LIVE
    assert payload['unrequested_candidates'] == ['scripts/extra.sh']


def test_false_claim_a_reader_acts_on_is_blocking_and_a_true_claim_is_not_reported(env: Env) -> None:
    env.plan()
    reports = [
        {
            'source': 'TASK-3 note',
            'claim': 'all tests pass',
            'holds': False,
            'reader_acts_on': True,
            'fix_kind': 'correction',
        },
        {'source': 'TASK-4 note', 'claim': 'docs updated', 'holds': True},
        {'source': 'TASK-5 note', 'claim': 'lint clean', 'holds': False, 'reader_acts_on': False},
    ]

    payload = _validate(env, _functional(self_reports=reports))

    assert [(f['kind'], f['ref'], f['severity']) for f in payload['findings']] == [
        ('false_self_report', 'TASK-3 note', 'blocking'),
        ('false_self_report', 'TASK-5 note', 'advisory'),
    ]
    assert payload['facts']['false_self_reports'] == 2


def test_unrequested_change_is_graded_on_its_consequence(env: Env) -> None:
    env.plan()
    changes = [
        {'path': 'scripts/extra.sh', 'consequential': True, 'reason': 'ships a script', 'fix_kind': 'correction'},
        {'path': 'doc/typo.md', 'consequential': False, 'reason': 'typo fix'},
    ]

    payload = _validate(env, _functional(unrequested_changes=changes))

    assert [(f['ref'], f['severity']) for f in payload['findings']] == [
        ('scripts/extra.sh', 'blocking'),
        ('doc/typo.md', 'advisory'),
    ]


# --- request D4: loop-back target and closure ----------------------------------------------


def test_implementation_gap_loops_back_to_execute_and_cannot_close(env: Env) -> None:
    env.plan()
    verdict = _functional()
    verdict['deliverables'][0] = {'number': 1, 'verdict': 'not_met', 'criteria': _criteria(1)}

    payload = _validate(env, verdict, verifier=ACCEPT)

    assert payload['loop_back_target'] == review_support.TARGET_EXECUTE
    assert payload['may_close'] is False


def test_correction_only_blocking_finding_loops_back_to_finalize(env: Env) -> None:
    env.plan()
    reports = [
        {
            'source': 'PR body',
            'claim': 'no API change',
            'holds': False,
            'reader_acts_on': True,
            'fix_kind': 'correction',
        }
    ]

    payload = _validate(env, _functional(self_reports=reports), verifier=ACCEPT)

    assert payload['loop_back_target'] == review_support.TARGET_FINALIZE
    assert payload['may_close'] is False


@pytest.mark.parametrize(
    ('verifier', 'status', 'may_close'),
    [
        (ACCEPT, _val.VERIFIER_ACCEPTED, True),
        (None, _val.VERIFIER_ABSENT, False),
        ({'grading_supported': True, 'may_close': False, 'reason': 'unsure'}, _val.VERIFIER_DECLINED, False),
        ({'grading_supported': 'yes'}, _val.VERIFIER_MALFORMED, False),
    ],
    ids=['accepted', 'absent', 'declined', 'malformed'],
)
def test_clean_round_closes_only_with_an_accepting_verifier(env: Env, verifier, status, may_close) -> None:
    env.plan()

    payload = _validate(env, _functional(), verifier=verifier)

    assert payload['loop_back_target'] == review_support.TARGET_NONE
    assert payload['verifier'] == status
    assert payload['may_close'] is may_close


@pytest.mark.parametrize(
    ('verifier', 'status'),
    [
        ({'grading_supported': True, 'may_close': False, 'reason': 'blocking remains'}, _val.VERIFIER_ACCEPTED),
        ({'grading_supported': False, 'may_close': False, 'reason': 'D1 is met'}, _val.VERIFIER_DECLINED),
    ],
    ids=['grading-confirmed', 'grading-rejected'],
)
def test_blocking_round_acceptance_follows_grading_supported_not_may_close(env: Env, verifier, status) -> None:
    """On a blocking round ``may_close: false`` is the required answer, so it never reads as a refusal."""
    env.plan()
    verdict = _functional()
    verdict['deliverables'][0] = {'number': 1, 'verdict': 'not_met', 'criteria': _criteria(1)}

    payload = _validate(env, verdict, verifier=verifier)

    assert payload['verifier'] == status
    assert payload['may_close'] is False


# --- request D5: a delta round covers only the deliverables its change touches -------------


def test_delta_round_keeps_only_the_deliverable_declaring_the_changed_file(env: Env) -> None:
    env.plan()
    env.repo()
    anchor = env.commit({'src/parser.py': 'p\n', 'doc/parser.md': 'd\n'})
    env.commit({'doc/parser.md': 'd2\n'})
    env.anchor(anchor)

    payload = _attr.compute_attribution(PLAN_ID, STEP)

    assert payload['round_kind'] == _attr.ROUND_DELTA
    assert payload['changed_paths'] == ['doc/parser.md']
    assert [row['number'] for row in payload['deliverables']] == [2]
    assert payload['deliverable_count'] == 1
    assert {row['path'] for row in payload['files']} == {'doc/parser.md'}
    assert payload['unrequested_candidates'] == []


def test_delta_round_keeps_the_deliverable_the_ledger_attributes_the_changed_file_to(env: Env) -> None:
    env.plan()
    env.repo()
    anchor = env.commit({'src/parser.py': 'p\n', 'src/helper.py': 'h\n'})
    env.ledger = [_change_row('D1', anchor, ['src/parser.py', 'src/helper.py'])]
    env.commit({'src/helper.py': 'h2\n'})
    env.anchor(anchor)

    payload = _attr.compute_attribution(PLAN_ID, STEP)

    assert [row['number'] for row in payload['deliverables']] == [1]
    row = payload['deliverables'][0]
    assert (row['declared_count'], row['attributed_count']) == (2, 2)


def test_delta_step_without_an_anchored_firing_is_a_full_round(env: Env) -> None:
    env.plan()
    env.repo()
    env.commit({'src/parser.py': 'p\n'})
    env.anchor(None)

    payload = _attr.compute_attribution(PLAN_ID, STEP)

    assert (payload['round_kind'], payload['round_reason']) == (_attr.ROUND_FULL, 'first_firing')
    assert 'changed_paths' not in payload
    assert payload['deliverable_count'] == 2


# --- request D12: an uncited code finding is rejected --------------------------------------


def test_uncited_code_finding_is_rejected_and_the_verdict_is_invalid(env: Env) -> None:
    verdict = {'findings': [_code_finding(rule={})], 'domains_reviewed': ['python'], 'files_read': ['src/parser.py']}

    payload = _validate(env, verdict, kind='code')

    assert payload['valid'] is False
    assert payload['rejected_findings'] == [{'finding': 1, 'missing': 'rule'}]
    assert payload['findings'] == []
    assert not {'facts', 'loop_back_target'} & set(payload)


def test_cited_code_finding_is_accepted_and_graded(env: Env) -> None:
    verdict = {'findings': [_code_finding()], 'domains_reviewed': ['python'], 'files_read': ['src/parser.py']}

    payload = _validate(env, verdict, kind='code')

    assert payload['valid'] is True
    assert payload['rejected_findings'] == []
    assert [(f['ref'], f['severity']) for f in payload['findings']] == [('src/parser.py:12', 'blocking')]
    assert payload['facts'] == {
        'domains_reviewed': 1,
        'files_read': 1,
        'rules_cited': 1,
        'blocking_count': 1,
        'advisory_count': 0,
    }
    assert payload['loop_back_target'] == review_support.TARGET_FINALIZE


# --- clause 5: ledger attribution needs the commit on the branch ---------------------------


def test_ledger_attribution_holds_on_branch_and_falls_back_when_the_commit_is_off_branch(env: Env) -> None:
    env.plan()
    base = env.repo()
    sha = env.commit({'src/parser.py': 'p\n', 'src/helper.py': 'h\n', 'doc/parser.md': 'd\n'})
    env.ledger = [_change_row('D1', sha, ['src/parser.py', 'src/helper.py']), _change_row(2, base, ['doc/parser.md'])]

    payload = _attr.compute_attribution(PLAN_ID, None)

    rows = {row['number']: row for row in payload['deliverables']}
    assert (rows[1]['attribution_source'], rows[1]['reason']) == (_attr.SOURCE_LEDGER, _attr.REASON_NONE)
    assert (rows[2]['attribution_source'], rows[2]['reason']) == (
        _attr.SOURCE_DECLARED_ONLY,
        _attr.REASON_COMMIT_NOT_ON_BRANCH,
    )
    origins = {row['path']: row['origin'] for row in payload['files'] if row['deliverable'] == 1}
    assert origins == {'src/helper.py': 'ledger', 'src/parser.py': 'both', 'test/test_parser.py': 'declared'}
    assert payload['unrequested_candidates'] == []


def test_ledger_rows_for_another_deliverable_only_name_the_absent_id(env: Env) -> None:
    env.plan()
    env.repo()
    sha = env.commit({'src/parser.py': 'p\n'})
    env.ledger = [_change_row('D1', sha, ['src/parser.py'])]

    rows = {row['number']: row for row in _attr.compute_attribution(PLAN_ID, None)['deliverables']}

    assert rows[2]['reason'] == _attr.REASON_DELIVERABLE_ID_ABSENT


def test_unresolvable_worktree_omits_the_candidates_and_names_why_the_ledger_is_unused(
    env: Env, outside_repo_dir: Path
) -> None:
    env.plan()
    env.worktree = outside_repo_dir
    env.ledger = [_change_row('D1', 'a' * 40, ['src/parser.py'])]

    payload = _attr.compute_attribution(PLAN_ID, None)

    assert payload['footprint_source'] == _attr.FOOTPRINT_UNRESOLVED
    assert 'unrequested_candidates' not in payload
    assert payload['deliverables'][0]['reason'] == _attr.REASON_BRANCH_UNRESOLVED


def test_captured_footprint_is_the_fallback_when_the_worktree_is_gone(env: Env, outside_repo_dir: Path) -> None:
    env.plan(realized_footprint=['src/parser.py', 'scripts/extra.sh'])
    env.worktree = outside_repo_dir

    payload = _attr.compute_attribution(PLAN_ID, None)

    assert payload['footprint_source'] == _attr.FOOTPRINT_CAPTURED
    assert payload['unrequested_candidates'] == ['scripts/extra.sh']


# --- clause D: declared domains united with footprint-matched ones -------------------------


def test_domains_unite_declared_and_footprint_matched_with_provenance(env: Env) -> None:
    env.plan(domains=['python', 'oci'])
    env.repo()
    env.commit({'src/parser.py': 'p\n', 'doc/parser.md': 'd\n'})

    payload = _attr.compute_domains(PLAN_ID)

    assert payload['domains'] == [
        {'domain': 'documentation', 'provenance': _attr.PROVENANCE_FOOTPRINT},
        {'domain': 'oci', 'provenance': _attr.PROVENANCE_DECLARED},
        {'domain': 'python', 'provenance': _attr.PROVENANCE_BOTH},
    ]
    assert payload['domain_count'] == 3


def test_domains_match_the_captured_footprint_when_the_worktree_is_gone(env: Env, outside_repo_dir: Path) -> None:
    env.plan(domains=['oci'], realized_footprint=['src/parser.py'])
    env.worktree = outside_repo_dir

    payload = _attr.compute_domains(PLAN_ID)

    assert payload['footprint_source'] == _attr.FOOTPRINT_CAPTURED
    assert payload['domains'] == [
        {'domain': 'oci', 'provenance': _attr.PROVENANCE_DECLARED},
        {'domain': 'python', 'provenance': _attr.PROVENANCE_FOOTPRINT},
    ]


def test_domains_fail_closed_when_the_footprint_cannot_be_derived(env: Env, outside_repo_dir: Path) -> None:
    """Without a footprint the verb errors instead of answering with the declared domains alone."""
    env.plan(domains=['documentation'])
    env.worktree = outside_repo_dir

    payload = _attr.compute_domains(PLAN_ID)

    assert (payload['status'], payload['error']) == ('error', 'footprint_unresolved')
    assert payload['footprint_source'] == _attr.FOOTPRINT_UNRESOLVED
    assert 'domains' not in payload


# --- request D1: the output shape does not depend on the language --------------------------


def _shape(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _shape(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_shape(value[0])] if value else []
    return type(value).__name__


def test_java_only_and_python_only_plans_produce_the_same_output_shape(env: Env) -> None:
    shapes = []
    for plan_id, files in (('python-only-plan', PY_FILES), ('java-only-plan', JAVA_FILES)):
        env.plan(files, plan_id=plan_id)
        env.repo(plan_id)
        env.commit(
            {path: 'x\n' for path, intent in files[1] + files[2] if intent != 'read'} | {'scripts/extra.sh': 'x\n'}
        )
        attribution = _attr.compute_attribution(plan_id, None)
        verifier = env.write('verifier.json', ACCEPT)
        validation = review_support.run_validate(
            plan_id, 'functional', env.write('verdict.json', _functional()), verifier
        )
        shapes.append((_shape(attribution), _shape(validation)))

    assert shapes[0] == shapes[1]


# --- error envelopes and the CLI ------------------------------------------------------------


def test_unreadable_verdict_and_missing_outline_are_named_errors(env: Env) -> None:
    missing = review_support.run_validate(PLAN_ID, 'code', str(env.tmp_path / 'absent.json'), None)
    no_outline = _validate(env, _functional())

    assert (missing['status'], missing['error']) == ('error', 'verdict_file_unreadable')
    assert (no_outline['status'], no_outline['error']) == ('error', 'outline_not_found')


def test_cli_validate_emits_toon_and_exits_zero(env: Env, monkeypatch, capsys) -> None:
    env.plan()
    argv = ['review_support.py', 'validate', '--plan-id', PLAN_ID, '--kind', 'functional']
    argv += ['--verdict-file', env.write('verdict.json', _functional()), '--verifier-file', env.write('v.json', ACCEPT)]
    monkeypatch.setattr(sys, 'argv', argv)

    exit_code = review_support.main()

    parsed = parse_toon(capsys.readouterr().out)
    assert exit_code == 0
    assert (parsed['status'], parsed['valid'], parsed['may_close']) == ('success', True, True)
    assert parsed['facts']['deliverables_met'] == 2


# --- PLAN-LB-204 D1: an accepted-scope set for unrequested changes -------------------------


def _unrequested(path: str, consequential: bool = True) -> dict[str, Any]:
    return {
        'path': path,
        'consequential': consequential,
        'reason': 'the operator asked for it',
        'fix_kind': 'correction',
    }


def _unrequested_findings(payload: dict[str, Any]) -> list[dict[str, Any]]:
    return [finding for finding in payload['findings'] if finding['kind'] == 'unrequested_change']


def test_an_operator_acceptance_records_the_path_and_content_hash_and_validate_lists_it(env: Env) -> None:
    """The accepted set names the path AND the content; validate lists it and files no finding."""
    env.plan()
    env.repo()
    env.commit({'scripts/extra.sh': 'echo hi\n'})
    env.status()

    recorded = review_support.run_accept_scope(PLAN_ID, ['scripts/extra.sh'])

    assert recorded['status'] == 'success', recorded
    assert [(entry['path'], len(entry['content_hash'])) for entry in recorded['accepted']] == [('scripts/extra.sh', 64)]
    assert _snap.accepted_unrequested_changes(PLAN_ID) == recorded['accepted']

    payload = _validate(env, _functional(unrequested_changes=[_unrequested('scripts/extra.sh')]), verifier=ACCEPT)

    assert _unrequested_findings(payload) == []
    assert payload['accepted_unrequested_changes'] == recorded['accepted']
    assert payload['may_close'] is True


def test_a_changed_accepted_file_is_raised_again(env: Env) -> None:
    """No acceptance is path-only: a moved content hash makes the file a candidate once more."""
    env.plan()
    env.repo()
    env.commit({'scripts/extra.sh': 'echo hi\n'})
    env.status()
    assert review_support.run_accept_scope(PLAN_ID, ['scripts/extra.sh'])['status'] == 'success'
    env.commit({'scripts/extra.sh': 'echo bye\n'})

    payload = _validate(env, _functional(unrequested_changes=[_unrequested('scripts/extra.sh')]), verifier=ACCEPT)

    assert [(f['ref'], f['severity']) for f in _unrequested_findings(payload)] == [('scripts/extra.sh', 'blocking')]
    assert payload['accepted_unrequested_changes'] == []
    assert payload['may_close'] is False


def test_a_renamed_accepted_file_is_raised_under_its_new_path(env: Env) -> None:
    """A rename is a new path: the acceptance names where the content was, not where it is."""
    env.plan()
    env.repo()
    env.commit({'scripts/extra.sh': 'echo hi\n'})
    env.status()
    assert review_support.run_accept_scope(PLAN_ID, ['scripts/extra.sh'])['status'] == 'success'
    _git(env.worktree, 'mv', 'scripts/extra.sh', 'scripts/extra-renamed.sh')
    _git(env.worktree, 'commit', '--quiet', '-m', 'rename')

    payload = _validate(
        env, _functional(unrequested_changes=[_unrequested('scripts/extra-renamed.sh')]), verifier=ACCEPT
    )

    assert [f['ref'] for f in _unrequested_findings(payload)] == ['scripts/extra-renamed.sh']
    assert payload['accepted_unrequested_changes'] == []


def test_a_deleted_accepted_file_is_raised_because_its_hash_cannot_be_computed(env: Env) -> None:
    """A file whose hash cannot be computed is raised, not accepted."""
    env.plan()
    env.repo()
    env.commit({'scripts/extra.sh': 'echo hi\n'})
    env.status()
    assert review_support.run_accept_scope(PLAN_ID, ['scripts/extra.sh'])['status'] == 'success'
    _git(env.worktree, 'rm', 'scripts/extra.sh')
    _git(env.worktree, 'commit', '--quiet', '-m', 'delete')

    assert _snap.file_content_hash(env.worktree, 'scripts/extra.sh') is None
    payload = _validate(env, _functional(unrequested_changes=[_unrequested('scripts/extra.sh')]), verifier=ACCEPT)

    assert [(f['ref'], f['severity']) for f in _unrequested_findings(payload)] == [('scripts/extra.sh', 'blocking')]
    assert payload['accepted_unrequested_changes'] == []


def test_an_acceptance_recorded_at_one_head_is_read_at_a_later_head(env: Env) -> None:
    """An unchanged accepted file is not asked about at another head."""
    env.plan()
    env.repo()
    env.commit({'scripts/extra.sh': 'echo hi\n'})
    env.status()
    recorded = review_support.run_accept_scope(PLAN_ID, ['scripts/extra.sh'])
    env.commit({'doc/parser.md': 'd\n'})

    payload = _validate(env, _functional(unrequested_changes=[_unrequested('scripts/extra.sh')]), verifier=ACCEPT)

    assert _unrequested_findings(payload) == []
    assert payload['accepted_unrequested_changes'] == recorded['accepted']


def test_accept_scope_reports_a_file_whose_content_hash_cannot_be_computed(env: Env) -> None:
    """The writer records only what it can hash and names what it refused."""
    env.plan()
    env.repo()
    env.commit({'scripts/extra.sh': 'echo hi\n'})
    env.status()

    recorded = review_support.run_accept_scope(PLAN_ID, ['scripts/missing.sh', 'scripts/extra.sh'])

    assert recorded['status'] == 'success', recorded
    assert [entry['path'] for entry in recorded['accepted']] == ['scripts/extra.sh']
    assert recorded['rejected'] == [{'path': 'scripts/missing.sh', 'reason': 'content_hash_uncomputable'}]


def test_a_symlink_loop_is_not_a_computable_hash(env: Env) -> None:
    """A path whose hash cannot be computed is refused, never raised as a crash."""
    root = env.tmp_path / 'loop'
    root.mkdir()
    (root / 'a').symlink_to(root / 'b')
    (root / 'b').symlink_to(root / 'a')

    assert _snap.file_content_hash(root, 'a') is None


def test_the_scope_set_and_the_removal_set_are_distinct_entries(env: Env) -> None:
    """The two sets share the store and the guard, never an entry."""
    env.plan()
    env.repo()
    env.commit({'scripts/extra.sh': 'echo hi\n'})
    env.status()
    assert _snap.record_accepted_removals(PLAN_ID, [{'identity': 'test_a', 'assertions_removed': 1}]) is True
    assert review_support.run_accept_scope(PLAN_ID, ['scripts/extra.sh'])['status'] == 'success'

    status = json.loads((env.plan_context.plan_dir_for(PLAN_ID) / _snap.STATUS_FILE).read_text(encoding='utf-8'))

    assert [entry['path'] for entry in status['metadata'][_snap.ACCEPTED_UNREQUESTED_CHANGES_KEY]] == [
        'scripts/extra.sh'
    ]
    assert [entry['identity'] for entry in status['metadata'][_snap.ACCEPTED_TEST_REMOVALS_KEY]] == ['test_a']
    assert _snap.accepted_test_removals(PLAN_ID) == [{'identity': 'test_a', 'assertions_removed': 1}]


# --- PLAN-LB-204 D2: the delta round consults the set --------------------------------------


def _delta_with_extra_file(env: Env) -> str:
    """Commit ``scripts/extra.sh`` as the delta anchor, accept it, then move one owned file."""
    env.plan()
    env.repo()
    anchor = env.commit({'scripts/extra.sh': 'echo hi\n'})
    env.status()
    assert review_support.run_accept_scope(PLAN_ID, ['scripts/extra.sh'])['status'] == 'success'
    env.commit({'doc/parser.md': 'd2\n'})
    env.anchor(anchor)
    return anchor


def test_a_delta_round_carries_an_accepted_narrowed_out_candidate_forward(env: Env) -> None:
    """A candidate the delta rule narrows out is carried forward WITH its acceptance."""
    _delta_with_extra_file(env)

    payload = _attr.compute_attribution(PLAN_ID, STEP)

    assert payload['round_kind'] == _attr.ROUND_DELTA
    assert payload['unrequested_candidates'] == []
    assert payload['carried_forward_accepted'] == [
        {'path': 'scripts/extra.sh', 'content_hash': _snap.file_content_hash(env.worktree, 'scripts/extra.sh')}
    ]


def test_a_delta_round_raises_a_narrowed_out_candidate_whose_accepted_content_moved(env: Env) -> None:
    """A narrowed-out path whose content no longer matches its acceptance is not carried forward."""
    env.plan()
    env.repo()
    env.commit({'scripts/extra.sh': 'v1\n'})
    env.status()
    assert review_support.run_accept_scope(PLAN_ID, ['scripts/extra.sh'])['status'] == 'success'
    head = env.commit({'scripts/extra.sh': 'v2\n'})
    env.anchor(head)

    payload = _attr.compute_attribution(PLAN_ID, STEP)

    assert payload['round_kind'] == _attr.ROUND_DELTA
    assert payload['unrequested_candidates'] == ['scripts/extra.sh']
    assert 'carried_forward_accepted' not in payload


def test_a_previous_blocking_entry_for_an_accepted_unchanged_path_is_not_raised(env: Env) -> None:
    """A verdict entry copied from an earlier round does not re-file a blocking finding."""
    env.plan()
    env.repo()
    env.commit({'scripts/extra.sh': 'echo hi\n'})
    env.status()
    assert review_support.run_accept_scope(PLAN_ID, ['scripts/extra.sh'])['status'] == 'success'

    payload = _validate(env, _functional(unrequested_changes=[_unrequested('scripts/extra.sh')]))

    assert payload['findings'] == []
    assert payload['facts']['unrequested_changes'] == 1


def test_an_unresolvable_scope_tree_omits_the_accepted_list(env: Env) -> None:
    """A scope check that never ran is omitted, not reported as an empty accepted set."""
    env.plan()
    env.worktree = env.tmp_path / 'gone'

    payload = _validate(env, _functional(unrequested_changes=[_unrequested('scripts/extra.sh')]))

    assert 'accepted_unrequested_changes' not in payload
    assert [f['ref'] for f in _unrequested_findings(payload)] == ['scripts/extra.sh']


def test_the_acceptance_root_refuses_a_worktree_bound_plan_with_no_worktree(env: Env, monkeypatch) -> None:
    """The matching tree follows the verdict grader's contract, never a cwd fallback."""
    env.plan()
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: None)
    monkeypatch.setattr(_attr, 'plan_uses_worktree', lambda _plan_id: True)
    assert _attr._acceptance_root(PLAN_ID) is None
    monkeypatch.setattr(_attr, 'plan_uses_worktree', lambda _plan_id: False)
    assert _attr._acceptance_root(PLAN_ID) == Path.cwd()


# --- the validator records the round it answered for -----------------------------------------

NO_FINDINGS = {'findings': [], 'domains_reviewed': ['python'], 'files_read': ['src/parser.py']}
CLEAN_VERDICTS = {'functional': _functional(), 'code': NO_FINDINGS}
BOTH_KINDS = pytest.mark.parametrize('kind', ['functional', 'code'])


def _recorded_round(kind: str) -> Any:
    return _snap.integrity_record(PLAN_ID).get(f'review_round_{kind}')


def _round_env(env: Env, **metadata: Any) -> str:
    """A plan with an outline, a repository and a status record; returns the graded head."""
    env.plan()
    base = env.repo()
    env.status(**metadata)
    return base


@BOTH_KINDS
def test_a_closing_round_is_recorded_with_its_kind_head_decision_and_digest(env: Env, kind: str) -> None:
    head = _round_env(env)

    payload = _validate(env, CLEAN_VERDICTS[kind], kind=kind, verifier=ACCEPT)

    assert payload['may_close'] is True
    assert (payload['round_recorded'], payload['round_head']) == (True, head)
    assert _recorded_round(kind) == {
        'kind': kind,
        'head': head,
        'may_close': True,
        'digest': _snap.path_digest(env.tmp_path / 'verdict.json'),
    }


@BOTH_KINDS
def test_a_call_without_a_verifier_answer_replaces_a_closing_round_with_a_non_closing_one(env: Env, kind: str) -> None:
    head = _round_env(env)
    _validate(env, CLEAN_VERDICTS[kind], kind=kind, verifier=ACCEPT)
    assert _recorded_round(kind)['may_close'] is True

    payload = _validate(env, CLEAN_VERDICTS[kind], kind=kind)

    assert payload['round_recorded'] is True
    assert (_recorded_round(kind)['may_close'], _recorded_round(kind)['head']) == (False, head)


def test_a_round_with_a_blocking_finding_is_recorded_as_not_closing(env: Env) -> None:
    _round_env(env)
    verdict = {**NO_FINDINGS, 'findings': [_code_finding()]}

    payload = _validate(env, verdict, kind='code', verifier={**ACCEPT, 'may_close': False})

    assert payload['verifier'] == 'accepted'
    assert _recorded_round('code')['may_close'] is False


def test_a_later_round_replaces_its_own_kind_and_leaves_the_rest_of_the_record(env: Env) -> None:
    first = _round_env(env, criteria_integrity={'unrelated': 'kept'})
    _validate(env, CLEAN_VERDICTS['functional'], verifier=ACCEPT)
    _validate(env, CLEAN_VERDICTS['code'], kind='code', verifier=ACCEPT)
    second = env.commit({'src/parser.py': 'x = 1\n'})

    _validate(env, CLEAN_VERDICTS['code'], kind='code', verifier=ACCEPT)

    assert _recorded_round('code')['head'] == second
    assert _recorded_round('functional')['head'] == first
    assert _snap.integrity_record(PLAN_ID)['unrelated'] == 'kept'


def test_an_invalid_verdict_is_recorded_as_not_closing(env: Env) -> None:
    _round_env(env)
    _validate(env, CLEAN_VERDICTS['code'], kind='code', verifier=ACCEPT)
    broken = {**NO_FINDINGS, 'findings': [_code_finding(location='')]}

    payload = _validate(env, broken, kind='code', verifier=ACCEPT)

    assert payload['valid'] is False
    assert _recorded_round('code')['may_close'] is False


def test_an_unreadable_verdict_file_leaves_no_closing_round_behind(env: Env) -> None:
    """A round that could not be read is not the round the earlier record describes."""
    _round_env(env)
    _validate(env, CLEAN_VERDICTS['code'], kind='code', verifier=ACCEPT)

    payload = review_support.run_validate(PLAN_ID, 'code', str(env.tmp_path / 'gone.json'), None)

    assert (payload['status'], payload['error']) == ('error', 'verdict_file_unreadable')
    assert payload['round_recorded'] is True
    assert (_recorded_round('code')['may_close'], _recorded_round('code')['digest']) == (False, 'unknown')


def test_a_grading_that_raises_leaves_no_closing_round_behind(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    """The failure stays visible to the caller, and the earlier closing round does not survive it."""
    head = _round_env(env)
    _validate(env, CLEAN_VERDICTS['code'], kind='code', verifier=ACCEPT)
    assert _recorded_round('code')['may_close'] is True

    def _raise(*_args: Any) -> None:
        raise ValueError('undecodable citation')

    monkeypatch.setattr(review_support, 'validate_code', _raise)
    with pytest.raises(ValueError, match='undecodable citation'):
        _validate(env, CLEAN_VERDICTS['code'], kind='code', verifier=ACCEPT)

    assert (_recorded_round('code')['may_close'], _recorded_round('code')['head']) == (False, head)


@pytest.mark.parametrize('tree', ['nested', 'gone'])
def test_an_unresolvable_head_is_recorded_as_unknown_never_as_another_trees(env: Env, tree: str) -> None:
    """A directory that is no checkout of its own must not lend the enclosing checkout's head."""
    _round_env(env)
    env.worktree = env.worktree / tree
    if tree == 'nested':
        env.worktree.mkdir()

    payload = _validate(env, CLEAN_VERDICTS['code'], kind='code', verifier=ACCEPT)

    assert (payload['round_recorded'], payload['round_head']) == (True, 'unknown')
    assert _recorded_round('code')['head'] == 'unknown'


def test_a_round_that_could_not_be_recorded_is_reported(env: Env) -> None:
    """The answer itself stands; the missing record is named instead of passing in silence."""
    env.plan()
    env.repo()

    payload = _validate(env, CLEAN_VERDICTS['code'], kind='code', verifier=ACCEPT)

    assert (payload['status'], payload['may_close']) == ('success', True)
    assert payload['round_recorded'] is False
    assert payload['round_record_error'] == 'status_record_not_written'
    assert _recorded_round('code') is None


def test_validating_an_unknown_plan_creates_no_plan_directory(env: Env) -> None:
    """The status lock would create the directory it sits in; a mistyped id must leave no trace."""
    env.repo()

    payload = review_support.run_validate('no-such-plan', 'code', env.write('verdict.json', NO_FINDINGS), None)

    assert payload['round_recorded'] is False
    assert not review_support.base_path('plans', 'no-such-plan').exists()
