#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for reversal_check.py.

Drive the script through its own argparse entry point. Each test writes a
decisions document and a unified diff under ``tmp_path`` and reads the TOON
verdict back. The cases cover the four edges the deliverable names — no
approved decisions, a decision with no checkable form, a diff that touches a
decided path without reversing it, and a diff that reverses one — plus the three
readable check forms and the fail-closed error paths.
"""

from __future__ import annotations

import json

import pytest
import reversal_check as rc
from toon_parser import parse_toon


def _decisions(*entries: dict) -> dict:
    """Wrap decision entries in the documented container."""
    return {'decisions': list(entries)}


def _entry(decision_id: str, check: dict | None = None) -> dict:
    """Build one decision, prose-only when ``check`` is omitted."""
    entry: dict = {'id': decision_id, 'statement': f'decision {decision_id}'}
    if check is not None:
        entry['check'] = check
    return entry


def _run_raw(tmp_path, decisions: dict, diff: str, capsys) -> tuple[int, str]:
    """Write both inputs, run the script, and return ``(rc, raw stdout)``."""
    decisions_path = tmp_path / 'decisions.json'
    decisions_path.write_text(json.dumps(decisions), encoding='utf-8')
    diff_path = tmp_path / 'changes.patch'
    diff_path.write_text(diff, encoding='utf-8')

    code = rc.main(['check', '--decisions', str(decisions_path), '--diff', str(diff_path)])
    return code, capsys.readouterr().out


def _run(tmp_path, decisions: dict, diff: str, capsys) -> tuple[int, dict]:
    """Run the script and return ``(rc, parsed TOON)``."""
    code, out = _run_raw(tmp_path, decisions, diff, capsys)
    return code, parse_toon(out)


def _modify(path: str, removed: tuple[str, ...], added: tuple[str, ...]) -> str:
    """Build a one-file unified diff from removed and added content lines."""
    body = ''.join(f'-{line}\n' for line in removed) + ''.join(f'+{line}\n' for line in added)
    return (
        f'diff --git a/{path} b/{path}\n'
        f'--- a/{path}\n'
        f'+++ b/{path}\n'
        f'@@ -1,{len(removed) + 1} +1,{len(added) + 1} @@\n'
        f' context\n'
        f'{body}'
    )


def _delete(path: str, removed: tuple[str, ...]) -> str:
    """Build a one-file unified diff that deletes ``path``."""
    body = ''.join(f'-{line}\n' for line in removed)
    return (
        f'diff --git a/{path} b/{path}\n'
        f'deleted file mode 100644\n'
        f'--- a/{path}\n'
        f'+++ /dev/null\n'
        f'@@ -1,{len(removed)} +0,0 @@\n'
        f'{body}'
    )


# ---------------------------------------------------------------------------
# The four named edges
# ---------------------------------------------------------------------------


def test_no_approved_decisions_is_clean(tmp_path, capsys):
    """Edge: no approved decisions — a clean verdict, not a not_checkable one."""
    reversed_diff = _modify('src/parser.py', ('def parse_legacy(self):',), ())
    code, payload = _run(tmp_path, _decisions(), reversed_diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['decisions_count'] == 0
    assert payload['checkable_count'] == 0
    assert payload['not_checkable'] == []
    assert payload['reversal_count'] == 0
    assert payload['findings'] == []


def test_prose_only_decision_is_not_checkable_and_not_a_pass(tmp_path, capsys):
    """Edge: a decision recorded in prose only is named, never counted as a pass."""
    diff = _modify('src/parser.py', ('anything',), ())
    code, payload = _run(tmp_path, _decisions(_entry('UA-001')), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['decisions_count'] == 1
    assert payload['checkable_count'] == 0
    assert payload['not_checkable'] == ['UA-001']
    assert payload['reversal_count'] == 0
    assert payload['findings'] == []


def test_unreadable_check_kind_is_not_checkable(tmp_path, capsys):
    """Edge: a check form the script cannot read is not_checkable, not a pass."""
    check = {'kind': 'made_up_kind', 'path': 'src/parser.py'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-005', check)), _modify('src/p.py', ('x',), ()), capsys)

    assert code == 0
    assert payload['not_checkable'] == ['UA-005']
    assert payload['checkable_count'] == 0
    assert payload['reversal_count'] == 0


def test_check_missing_its_value_is_not_checkable(tmp_path, capsys):
    """A line check with no ``value`` cannot be read, so it is not_checkable."""
    check = {'kind': 'line_preserved', 'path': 'src/parser.py'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-006', check)), _modify('src/p.py', ('x',), ()), capsys)

    assert code == 0
    assert payload['not_checkable'] == ['UA-006']
    assert payload['reversal_count'] == 0


def test_touch_without_reversal_is_clean(tmp_path, capsys):
    """Edge: the diff touches the decided path but removes nothing it preserves."""
    check = {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'def parse_legacy('}
    diff = _modify('src/parser.py', ('    def parse(self, text):',), ('    def parse(self, text: str) -> None:',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-002', check)), diff, capsys)

    assert code == 0
    assert payload['checkable_count'] == 1
    assert payload['reversal_count'] == 0
    assert payload['findings'] == []


def test_untouched_decided_path_is_clean(tmp_path, capsys):
    """A diff that never touches the decided path reverses nothing."""
    check = {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'def parse_legacy('}
    diff = _modify('src/other.py', ('X = 1',), ('X = 2',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-002', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 0


# ---------------------------------------------------------------------------
# The three readable check forms
# ---------------------------------------------------------------------------


def test_line_preserved_removal_is_a_finding_naming_decision_and_path(tmp_path, capsys):
    """Edge: a diff that removes a preserved line reverses the decision."""
    check = {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'def parse_legacy('}
    diff = _modify('src/parser.py', ('    def parse_legacy(self, text):',), ())
    code, payload = _run(tmp_path, _decisions(_entry('UA-002', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 1
    [finding] = payload['findings']
    assert finding['decision'] == 'UA-002'
    assert finding['path'] == 'src/parser.py'


def test_line_absent_addition_is_a_finding(tmp_path, capsys):
    """A diff that adds a forbidden line reverses a line_absent decision."""
    check = {'kind': 'line_absent', 'path': 'src/config.py', 'value': 'legacy_flag'}
    diff = _modify('src/config.py', (), ('legacy_flag = True',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-004', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 1
    [finding] = payload['findings']
    assert finding['decision'] == 'UA-004'
    assert finding['path'] == 'src/config.py'


def test_path_preserved_deletion_is_a_finding(tmp_path, capsys):
    """A diff that deletes a preserved path reverses a path_preserved decision."""
    check = {'kind': 'path_preserved', 'path': 'src/keep.py'}
    diff = _delete('src/keep.py', ('KEEP = 1', 'KEEP2 = 2'))
    code, payload = _run(tmp_path, _decisions(_entry('UA-003', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 1
    [finding] = payload['findings']
    assert finding['decision'] == 'UA-003'
    assert finding['path'] == 'src/keep.py'


def test_path_preserved_modification_is_clean(tmp_path, capsys):
    """Modifying a preserved path without deleting it reverses nothing."""
    check = {'kind': 'path_preserved', 'path': 'src/keep.py'}
    diff = _modify('src/keep.py', ('KEEP = 1',), ('KEEP = 2',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-003', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 0


def test_finding_carries_exactly_decision_path_and_detail(tmp_path, capsys):
    """The consumer-visible finding fields are exactly the named three."""
    check = {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'}
    diff = _modify('src/parser.py', ('keep-me',), ())
    _code, payload = _run(tmp_path, _decisions(_entry('UA-002', check)), diff, capsys)

    [finding] = payload['findings']
    assert set(finding) == {'decision', 'path', 'detail'}


# ---------------------------------------------------------------------------
# Hunk-state correctness
# ---------------------------------------------------------------------------


def test_removed_content_line_starting_with_dashes_is_content_not_a_header(tmp_path, capsys):
    """A removed ``-- x`` line renders as ``--- x`` but is content, not a header."""
    check = {'kind': 'line_preserved', 'path': 'src/markers.py', 'value': '-- legacy marker'}
    diff = _modify('src/markers.py', ('-- legacy marker',), ('new marker',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-006', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 1
    assert payload['findings'][0]['decision'] == 'UA-006'


# ---------------------------------------------------------------------------
# Determinism
# ---------------------------------------------------------------------------


def test_same_inputs_yield_the_same_verdict(tmp_path, capsys):
    """The check is deterministic: the same decisions and diff yield one verdict."""
    decisions = _decisions(
        _entry('UA-002', {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'}),
        _entry('UA-001'),
    )
    diff = _modify('src/parser.py', ('keep-me',), ())

    first_code, first_out = _run_raw(tmp_path, decisions, diff, capsys)
    second_code, second_out = _run_raw(tmp_path, decisions, diff, capsys)

    assert first_code == second_code == 0
    assert first_out == second_out


# ---------------------------------------------------------------------------
# Fail-closed error paths
# ---------------------------------------------------------------------------


def test_missing_decisions_file_is_an_error(tmp_path, capsys):
    """An unreadable decisions file is an error, never an empty clean verdict."""
    diff_path = tmp_path / 'changes.patch'
    diff_path.write_text(_modify('src/x.py', ('a',), ()), encoding='utf-8')

    code = rc.main(['check', '--decisions', str(tmp_path / 'absent.json'), '--diff', str(diff_path)])
    payload = parse_toon(capsys.readouterr().out)

    assert code == 1
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DECISIONS_UNREADABLE


def test_decisions_document_without_a_list_is_an_error(tmp_path, capsys):
    """A decisions object with no ``decisions`` list is an invalid document."""
    code, payload = _run(tmp_path, {}, _modify('src/x.py', ('a',), ()), capsys)

    assert code == 1
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DECISIONS_INVALID


def test_decisions_entry_without_an_id_is_an_error(tmp_path, capsys):
    """A decision that names no id cannot be reported, so the document is invalid."""
    code, payload = _run(tmp_path, _decisions({'statement': 'no id'}), _modify('src/x.py', ('a',), ()), capsys)

    assert code == 1
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DECISIONS_INVALID


def test_rename_shaped_diff_is_an_error(tmp_path, capsys):
    """A rename block fails closed: the caller must re-produce the diff with --no-renames."""
    rename_diff = (
        'diff --git a/src/old.py b/src/new.py\nsimilarity index 100%\nrename from src/old.py\nrename to src/new.py\n'
    )
    code, payload = _run(tmp_path, _decisions(), rename_diff, capsys)

    assert code == 1
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_RENAME_SHAPE


def test_missing_diff_file_is_an_error(tmp_path, capsys):
    """An unreadable diff is an error, never a clean verdict."""
    decisions_path = tmp_path / 'decisions.json'
    decisions_path.write_text(json.dumps(_decisions()), encoding='utf-8')

    code = rc.main(['check', '--decisions', str(decisions_path), '--diff', str(tmp_path / 'absent.patch')])
    payload = parse_toon(capsys.readouterr().out)

    assert code == 1
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_UNREADABLE


@pytest.mark.parametrize('check', [None, {'kind': 'path_preserved'}, {'kind': 'line_absent', 'path': ''}])
def test_unreadable_forms_never_count_as_a_pass(tmp_path, capsys, check):
    """Every form the script cannot read is reported, never silently passed."""
    code, payload = _run(tmp_path, _decisions(_entry('UA-007', check)), _modify('src/x.py', ('a',), ()), capsys)

    assert code == 0
    assert payload['not_checkable'] == ['UA-007']
    assert payload['checkable_count'] == 0
    assert payload['reversal_count'] == 0
