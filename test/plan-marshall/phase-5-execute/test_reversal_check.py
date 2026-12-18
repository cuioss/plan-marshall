#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for reversal_check.py.

Drive the script through its own argparse entry point. Each test writes a
decisions document and a unified diff under ``tmp_path`` and reads the TOON
verdict back. The cases cover the five counted edges — no approved decisions,
a decision with no checkable form, an untouched decided path, a touched but not
reversed path, and a reversal — the three readable check forms, the refused diff
shapes, and a diff produced through the documented recipe in a repository whose
``diff.mnemonicPrefix`` setting is on.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import reversal_check as rc
from decision_check import verdict_record_digest, verdict_record_is_authentic
from toon_parser import parse_toon

_WORKFLOW_MD = (
    Path(__file__).resolve().parents[3]
    / 'marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md'
)


def _documented_diff(repo: Path, base_ref: str, output: Path) -> str:
    """Run the producer command workflow.md documents and read its diff file."""
    text = _WORKFLOW_MD.read_text(encoding='utf-8')
    assert 'plan-marshall:phase-5-execute:reversal_check diff' in text
    code = rc.main(['diff', '--base-ref', base_ref, '--repo-root', str(repo), '--output', str(output)])
    assert code == 0
    return output.read_text(encoding='utf-8')


def _decisions(*entries: dict) -> dict:
    """Wrap decision entries in the documented container."""
    return {'decisions': list(entries)}


def _entry(decision_id: str, check: dict | None = None) -> dict:
    """Build one decision, prose-only when ``check`` is omitted."""
    entry: dict = {'id': decision_id, 'statement': f'decision {decision_id}'}
    if check is not None:
        entry['check'] = check
    return entry


def _run_raw(
    tmp_path,
    decisions: dict,
    diff: str,
    capsys,
    *,
    base_ref: str | None = None,
    repo_root: Path | None = None,
    verdict_out: Path | None = None,
) -> tuple[int, str]:
    """Write both inputs, run the script, and return ``(rc, raw stdout)``."""
    decisions_path = tmp_path / 'decisions.json'
    decisions_path.write_text(json.dumps(decisions), encoding='utf-8')
    diff_path = tmp_path / 'changes.patch'
    diff_path.write_text(diff, encoding='utf-8')
    argv = ['check', '--decisions', str(decisions_path), '--diff', str(diff_path)]
    if base_ref is not None:
        argv.extend(['--base-ref', base_ref])
    if repo_root is not None:
        argv.extend(['--repo-root', str(repo_root)])
    if verdict_out is not None:
        argv.extend(['--verdict-out', str(verdict_out)])

    code = rc.main(argv)
    return code, capsys.readouterr().out


def _run(
    tmp_path,
    decisions: dict,
    diff: str,
    capsys,
    *,
    base_ref: str | None = None,
    repo_root: Path | None = None,
    verdict_out: Path | None = None,
) -> tuple[int, dict]:
    """Run the script and return ``(rc, parsed TOON)``."""
    code, out = _run_raw(
        tmp_path,
        decisions,
        diff,
        capsys,
        base_ref=base_ref,
        repo_root=repo_root,
        verdict_out=verdict_out,
    )
    return code, parse_toon(out)


def _isolated_git_env() -> dict[str, str]:
    """An environment that isolates git config for the fixture repositories."""
    inherited = {
        'GIT_DIR',
        'GIT_WORK_TREE',
        'GIT_INDEX_FILE',
        'GIT_COMMON_DIR',
        'GIT_OBJECT_DIRECTORY',
        'GIT_ALTERNATE_OBJECT_DIRECTORIES',
    }
    env = {key: value for key, value in os.environ.items() if key not in inherited}
    env.update({'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_SYSTEM': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'})
    return env


def _base_repo(tmp_path: Path, files: dict[str, str], name: str = 'base-repo') -> tuple[Path, str]:
    """Create a real git repository whose HEAD holds ``files``; return ``(root, head_sha)``."""
    repo = tmp_path / name
    repo.mkdir()
    env = _isolated_git_env()

    def _git(*arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(['git', '-C', str(repo), *arguments], check=True, capture_output=True, text=True, env=env)

    _git('init', '-q')
    _git('config', 'user.email', 'test@example.com')
    _git('config', 'user.name', 'Test')
    for relative, content in files.items():
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')
    _git('add', '-A')
    _git('commit', '-q', '-m', 'base')
    head = _git('rev-parse', 'HEAD').stdout.strip()
    return repo, head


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
# The counted edges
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

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DECISIONS_UNREADABLE


def test_decisions_document_without_a_list_is_an_error(tmp_path, capsys):
    """A decisions object with no ``decisions`` list is an invalid document."""
    code, payload = _run(tmp_path, {}, _modify('src/x.py', ('a',), ()), capsys)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DECISIONS_INVALID


def test_decisions_entry_without_an_id_is_an_error(tmp_path, capsys):
    """A decision that names no id cannot be reported, so the document is invalid."""
    code, payload = _run(tmp_path, _decisions({'statement': 'no id'}), _modify('src/x.py', ('a',), ()), capsys)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DECISIONS_INVALID


def test_rename_shaped_diff_is_an_error(tmp_path, capsys):
    """A rename block fails closed: the caller must re-produce the diff with --no-renames."""
    rename_diff = (
        'diff --git a/src/old.py b/src/new.py\nsimilarity index 100%\nrename from src/old.py\nrename to src/new.py\n'
    )
    code, payload = _run(tmp_path, _decisions(), rename_diff, capsys)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_RENAME_SHAPE
    assert 'rename' in payload['detail']


def test_missing_diff_file_is_an_error(tmp_path, capsys):
    """An unreadable diff is an error, never a clean verdict."""
    decisions_path = tmp_path / 'decisions.json'
    decisions_path.write_text(json.dumps(_decisions()), encoding='utf-8')

    code = rc.main(['check', '--decisions', str(decisions_path), '--diff', str(tmp_path / 'absent.patch')])
    payload = parse_toon(capsys.readouterr().out)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_UNREADABLE


@pytest.mark.parametrize(
    'check',
    [
        None,
        {'kind': 'path_preserved'},
        {'kind': 'line_absent', 'path': ''},
        {'kind': 'line_preserved', 'path': 'src/x.py', 'value': 'a\nb'},
    ],
    ids=['prose', 'no-path', 'blank-path', 'multiline-value'],
)
def test_unreadable_forms_never_count_as_a_pass(tmp_path, capsys, check):
    """Every form the script cannot read is reported, never silently passed."""
    code, payload = _run(tmp_path, _decisions(_entry('UA-007', check)), _modify('src/x.py', ('a',), ()), capsys)

    assert code == 0
    assert payload['not_checkable'] == ['UA-007']
    assert payload['checkable_count'] == 0
    assert payload['reversal_count'] == 0


def test_duplicate_ids_are_an_error(tmp_path, capsys):
    """Two decisions sharing one id cannot be told apart, so the document is invalid."""
    decisions = _decisions(_entry('UA-1'), _entry('UA-1'))
    code, payload = _run(tmp_path, decisions, _modify('src/x.py', ('a',), ()), capsys)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DECISIONS_INVALID


def test_invalid_utf8_decisions_is_a_structured_error(tmp_path, capsys):
    """Non-UTF-8 bytes yield the structured unreadable error, not a traceback."""
    decisions_path = tmp_path / 'decisions.json'
    decisions_path.write_bytes(b'\xff\xfe\x00not-utf8')
    diff_path = tmp_path / 'changes.patch'
    diff_path.write_text(_modify('src/x.py', ('a',), ()), encoding='utf-8')

    code = rc.main(['check', '--decisions', str(decisions_path), '--diff', str(diff_path)])
    payload = parse_toon(capsys.readouterr().out)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DECISIONS_UNREADABLE


def test_unrecognized_diff_is_an_error(tmp_path, capsys):
    """A non-empty diff with no diff --git block is refused, not read as clean."""
    code, payload = _run(tmp_path, _decisions(), 'not a unified diff\n', capsys)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_UNRECOGNIZED
    assert 'no diff --git header' in payload['detail']


# ---------------------------------------------------------------------------
# Path decoding and headerless blocks
# ---------------------------------------------------------------------------


def test_quoted_git_path_is_decoded(tmp_path, capsys):
    """A C-quoted non-ASCII header path matches the decision's UTF-8 path."""
    quoted = '"a/caf\\303\\251.txt"'
    quoted_new = '"b/caf\\303\\251.txt"'
    diff = f'diff --git {quoted} {quoted_new}\n--- {quoted}\n+++ {quoted_new}\n@@ -1,1 +1,1 @@\n-keep-me\n+other\n'
    check = {'kind': 'line_preserved', 'path': 'caf\u00e9.txt', 'value': 'keep-me'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-008', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 1
    assert payload['findings'][0]['path'] == 'caf\u00e9.txt'


def test_binary_deletion_is_recorded_from_the_git_header(tmp_path, capsys):
    """A binary deletion has no ---/+++ header; its diff --git header still names it."""
    diff = (
        'diff --git a/src/blob.bin b/src/blob.bin\n'
        'deleted file mode 100644\n'
        'index abc..0000000\n'
        'Binary files a/src/blob.bin and /dev/null differ\n'
    )
    check = {'kind': 'path_preserved', 'path': 'src/blob.bin'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-009', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 1
    assert payload['findings'][0]['path'] == 'src/blob.bin'


def test_deleted_empty_file_is_recorded_from_the_git_header(tmp_path, capsys):
    """A deleted empty file has no ---/+++ header; its diff --git header still names it."""
    diff = (
        'diff --git a/src/empty.txt b/src/empty.txt\ndeleted file mode 100644\n'
        'index e69de29bb2d1d6434b8b29ae775ad8c2e48c5391..0000000000000000000000000000000000000000\n'
    )
    check = {'kind': 'path_preserved', 'path': 'src/empty.txt'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-010', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 1


def test_preserved_marker_readded_with_an_edit_is_not_checkable(tmp_path, capsys):
    """A marker removed and re-added cannot be told from a decoy in a diff — never a pass."""
    check = {'kind': 'line_preserved', 'path': 'src/f.py', 'value': 'def keep('}
    diff = _modify('src/f.py', ('def keep(x):',), ('def keep(x: int) -> None:',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-011', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 0
    assert payload['not_checkable'] == ['UA-011']
    assert payload['checkable_count'] == 0


def test_binary_change_under_a_line_decision_is_not_checkable(tmp_path, capsys):
    """A binary change carries no lines, so a line decision over it is not checkable."""
    diff = (
        'diff --git a/src/blob.bin b/src/blob.bin\n'
        'index abc..def 100644\n'
        'Binary files a/src/blob.bin and b/src/blob.bin differ\n'
    )
    check = {'kind': 'line_preserved', 'path': 'src/blob.bin', 'value': 'keep-me'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-012', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 0
    assert payload['not_checkable'] == ['UA-012']
    assert payload['checkable_count'] == 0


def test_truncated_block_is_an_error(tmp_path, capsys):
    """A block carrying only its header is truncated, not a clean no-op."""
    code, payload = _run(tmp_path, _decisions(), 'diff --git a/src/x.py b/src/x.py\n', capsys)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_UNRECOGNIZED


def test_path_containing_space_b_slash_is_parsed(tmp_path, capsys):
    """A path that itself contains ' b/' is not split at that occurrence."""
    path = 'q b/r'
    diff = (
        f'diff --git a/{path} b/{path}\ndeleted file mode 100644\n--- a/{path}\n+++ /dev/null\n@@ -1 +0,0 @@\n-gone\n'
    )
    check = {'kind': 'path_preserved', 'path': path}
    code, payload = _run(tmp_path, _decisions(_entry('UA-013', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 1
    assert payload['findings'][0]['path'] == path


def test_control_character_in_id_is_an_error(tmp_path, capsys):
    """A control character in an id could break the TOON envelope, so it is rejected."""
    code, payload = _run(
        tmp_path, _decisions({'id': 'UA' + chr(10) + '1', 'statement': 'x'}), _modify('src/x.py', ('a',), ()), capsys
    )

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DECISIONS_INVALID


@pytest.mark.parametrize('decision_id', ['UA,1', ' UA-1', 'UA-1 '])
def test_an_id_that_confirmed_reading_cannot_name_is_rejected(tmp_path, capsys, decision_id):
    """An accepted id must be representable in the comma-separated, trimmed confirmation input."""
    code, payload = _run(
        tmp_path, _decisions({'id': decision_id, 'statement': 'x'}), _modify('src/x.py', ('a',), ()), capsys
    )

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DECISIONS_INVALID


def test_dot_slash_path_is_normalized(tmp_path, capsys):
    """A './'-prefixed decision path still matches the Git-relative diff path."""
    check = {'kind': 'line_preserved', 'path': './src/parser.py', 'value': 'keep-me'}
    diff = _modify('src/parser.py', ('keep-me',), ())
    code, payload = _run(tmp_path, _decisions(_entry('UA-014', check)), diff, capsys)

    assert code == 0
    assert payload['reversal_count'] == 1
    assert payload['findings'][0]['path'] == 'src/parser.py'


# ---------------------------------------------------------------------------
# The counted edges deliverable 2 makes readable
# ---------------------------------------------------------------------------

_KEPT = {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'def parse_legacy('}

_EDGE_CASES = [
    pytest.param(_decisions(), _modify('src/x.py', ('a',), ()), (0, 0, 0, 0), 0, [], id='no-decisions'),
    pytest.param(
        _decisions(_entry('UA-001')),
        _modify('src/x.py', ('a',), ()),
        (0, 0, 0, 0),
        1,
        ['UA-001'],
        id='prose-only',
    ),
    pytest.param(
        _decisions(_entry('UA-002', _KEPT)),
        _modify('src/other.py', ('a',), ('b',)),
        (1, 1, 0, 0),
        1,
        [],
        id='untouched-decided-path',
    ),
    pytest.param(
        _decisions(_entry('UA-002', _KEPT)),
        _modify('src/parser.py', ('unrelated',), ('other',)),
        (1, 0, 1, 0),
        1,
        [],
        id='touched-not-reversed',
    ),
    pytest.param(
        _decisions(_entry('UA-003', {'kind': 'line_absent', 'path': 'src/config.py', 'value': 'legacy_flag'})),
        _modify('src/config.py', ('other = 1',), ('other = 2',)),
        (1, 0, 1, 0),
        1,
        [],
        id='touched-not-reversed-line-absent',
    ),
    pytest.param(
        _decisions(_entry('UA-004', {'kind': 'path_preserved', 'path': 'src/keep.py'})),
        _modify('src/keep.py', ('KEEP = 1',), ('KEEP = 2',)),
        (1, 0, 1, 0),
        1,
        [],
        id='touched-not-reversed-path-preserved',
    ),
    pytest.param(
        _decisions(_entry('UA-002', _KEPT)),
        _modify('src/parser.py', ('    def parse_legacy(self, text):',), ()),
        (1, 0, 0, 1),
        1,
        [],
        id='reversal',
    ),
]


@pytest.mark.parametrize(('decisions', 'diff', 'counts', 'decisions_count', 'not_checkable'), _EDGE_CASES)
def test_each_edge_has_its_own_count(tmp_path, capsys, decisions, diff, counts, decisions_count, not_checkable):
    """Every named edge is readable from the counts, with one count per edge."""
    checkable, untouched, touched_not_reversed, reversals = counts

    code, payload = _run(tmp_path, decisions, diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['decisions_count'] == decisions_count
    assert payload['checkable_count'] == checkable
    assert payload['untouched_decided_path_count'] == untouched
    assert payload['touched_not_reversed_count'] == touched_not_reversed
    assert payload['reversal_count'] == reversals
    assert payload['not_checkable'] == not_checkable


def test_the_counts_partition_every_decision(tmp_path, capsys):
    """Every decision lands in exactly one edge count, so none is silently folded."""
    decisions = _decisions(
        _entry('UA-001'),
        _entry('UA-002', _KEPT),
        _entry('UA-003', {'kind': 'line_absent', 'path': 'src/config.py', 'value': 'legacy_flag'}),
        _entry('UA-004', {'kind': 'path_preserved', 'path': 'src/keep.py'}),
    )
    diff = _modify('src/parser.py', ('    def parse_legacy(self, text):',), ())

    _code, payload = _run(tmp_path, decisions, diff, capsys)

    assert payload['checkable_count'] == 3
    assert payload['untouched_decided_path_count'] == 2
    assert payload['touched_not_reversed_count'] == 0
    assert payload['reversal_count'] == 1
    assert len(payload['not_checkable']) == 1
    assert payload['checkable_count'] + len(payload['not_checkable']) == payload['decisions_count']


# ---------------------------------------------------------------------------
# Refused diff shapes (deliverable 1), each beside its well-formed control
# ---------------------------------------------------------------------------

_MNEMONIC_DIFF = (
    _modify('src/x.py', ('old',), ('new',)).replace('a/src/x.py', 'c/src/x.py').replace('b/src/x.py', 'w/src/x.py')
)

_NOPREFIX_DIFF = 'diff --git src/x.py src/x.py\n--- src/x.py\n+++ src/x.py\n@@ -1,1 +1,1 @@\n-old\n+new\n'

_COPY_DIFF = 'diff --git a/src/old.py b/src/new.py\nsimilarity index 100%\ncopy from src/old.py\ncopy to src/new.py\n'

_COPY_DIFF_WITHOUT_COPY_DETECTION_CONTROL = (
    'diff --git a/src/new.py b/src/new.py\n'
    'new file mode 100644\n'
    'index 0000000000000000000000000000000000000000..d00491fd7e5bb6fa28c517a0bb32b8b506539d4d\n'
    '--- /dev/null\n'
    '+++ b/src/new.py\n'
    '@@ -0,0 +1,1 @@\n'
    '+old\n'
)

_QUOTED_MNEMONIC_DIFF = (
    'diff --git "c/caf\\303\\251.py" "w/caf\\303\\251.py"\n'
    '--- "c/caf\\303\\251.py"\n'
    '+++ "w/caf\\303\\251.py"\n'
    '@@ -1,1 +1,1 @@\n'
    '-old\n'
    '+new\n'
)

_DELETION_WITHOUT_HUNK_DIFF = (
    'diff --git a/src/x.py b/src/x.py\ndeleted file mode 100644\n--- a/src/x.py\n+++ /dev/null\n'
)

_MISMATCHED_FILE_HEADER_DIFF = (
    'diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/other.py\n@@ -1,1 +1,1 @@\n-old\n+new\n'
)

_MISMATCHED_OLD_FILE_HEADER_DIFF = (
    'diff --git a/src/x.py b/src/x.py\n--- a/src/other.py\n+++ b/src/x.py\n@@ -1,1 +1,1 @@\n-old\n+new\n'
)

_HALF_MODE_DIFF = 'diff --git a/src/tool.sh b/src/tool.sh\nold mode 100644\n'

_NON_EMPTY_CREATION_WITHOUT_HUNK_DIFF = (
    'diff --git a/src/new.py b/src/new.py\nnew file mode 100644\nindex 0000000..1234567\n'
)

_MODE_AND_CONTENT_WITHOUT_HUNK_DIFF = (
    'diff --git a/src/tool.sh b/src/tool.sh\nold mode 100644\nnew mode 100755\nindex 1111111..2222222\n'
)

_ABBREVIATED_CREATION_DIFF = 'diff --git a/src/new.py b/src/new.py\nnew file mode 100644\nindex 0000..473a\n'

_ZERO_LINE_HUNK_DIFF = 'diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n@@ -0,0 +0,0 @@\n'

_UNTERMINATED_DIFF = 'diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n@@ -1,1 +1,1 @@\n-old\n+forbid'

_INCOMPLETE_BINARY_MARKER_DIFF = (
    'diff --git a/src/x.bin b/src/x.bin\nindex 1111111..2222222 100644\nBinary files a/src/x.bin and b/src/x.bin\n'
)

_OLD_HEADER_ONLY_DIFF = 'diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n@@ -1,1 +1,1 @@\n-old\n+new\n'

_MALFORMED_BACKSLASH_DIFF = (
    'diff --git a/src/x.py b/src/x.py\n'
    '--- a/src/x.py\n'
    '+++ b/src/x.py\n'
    '@@ -1,2 +1,2 @@\n'
    ' a\n'
    '\\ not the no-newline marker\n'
)

_LONE_TERMINAL_CR_DIFF = (
    'diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n@@ -1,1 +1,1 @@\n-old\n+new\r'
)

_OVERLONG_HUNK_COUNT_DIFF = (
    'diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n@@ -1,' + '9' * 5000 + ' +1,1 @@\n-old\n+new\n'
)

_CUT_BEFORE_HUNK_DIFF = 'diff --git a/src/x.py b/src/x.py\nsimilarity index 100%\n'

_CUT_AFTER_ONE_HUNK_DIFF = (
    'diff --git a/src/x.py b/src/x.py\n'
    '--- a/src/x.py\n'
    '+++ b/src/x.py\n'
    '@@ -1,1 +1,1 @@\n'
    '-old\n'
    '+new\n'
    '@@ -5,3 +5,3 @@\n'
    '-first\n'
    '+second\n'
)

_WELL_FORMED_BLOCK = _modify('src/x.py', ('old',), ('new',))

_WELL_FORMED_TWO_HUNKS = (
    'diff --git a/src/x.py b/src/x.py\n'
    '--- a/src/x.py\n'
    '+++ b/src/x.py\n'
    '@@ -1,1 +1,1 @@\n'
    '-old\n'
    '+new\n'
    '@@ -5,1 +5,1 @@\n'
    '-first\n'
    '+second\n'
)

_REFUSED_SHAPES = [
    pytest.param(_MNEMONIC_DIFF, 'cannot be split into one a/ b/ path', id='mnemonic-prefix'),
    pytest.param(_NOPREFIX_DIFF, 'cannot be split into one a/ b/ path', id='noprefix'),
    pytest.param(_COPY_DIFF, 'carries a copy', id='copy-block'),
    pytest.param(_QUOTED_MNEMONIC_DIFF, 'cannot be split into one a/ b/ path', id='quoted-mnemonic-prefix'),
    pytest.param(_DELETION_WITHOUT_HUNK_DIFF, 'carries file headers but no hunk', id='textual-headers-without-hunk'),
    pytest.param(_MISMATCHED_FILE_HEADER_DIFF, 'file-header path does not match', id='mismatched-file-header'),
    pytest.param(_MISMATCHED_OLD_FILE_HEADER_DIFF, 'file-header path does not match', id='mismatched-old-file-header'),
    pytest.param(_HALF_MODE_DIFF, 'mode change is missing one of its two halves', id='half-mode-change'),
    pytest.param(
        _NON_EMPTY_CREATION_WITHOUT_HUNK_DIFF, 'does not name the empty blob', id='non-empty-creation-without-hunk'
    ),
    pytest.param(
        _MODE_AND_CONTENT_WITHOUT_HUNK_DIFF,
        'index for different content but no hunk',
        id='mode-and-content-without-hunk',
    ),
    pytest.param(_ABBREVIATED_CREATION_DIFF, 'does not name the empty blob', id='abbreviated-creation-index'),
    pytest.param(_ZERO_LINE_HUNK_DIFF, 'zero lines on both sides', id='zero-line-hunk'),
    pytest.param(_UNTERMINATED_DIFF, 'does not end with a newline', id='unterminated-diff'),
    pytest.param(
        _INCOMPLETE_BINARY_MARKER_DIFF, 'index for different content but no hunk', id='incomplete-binary-marker'
    ),
    pytest.param(_OLD_HEADER_ONLY_DIFF, 'without both of its file headers', id='missing-new-file-header'),
    pytest.param(
        _MALFORMED_BACKSLASH_DIFF, 'backslash line that is not the no-newline marker', id='malformed-backslash'
    ),
    pytest.param(_LONE_TERMINAL_CR_DIFF, 'carries a line separator other than a newline', id='lone-terminal-cr'),
    pytest.param(_OVERLONG_HUNK_COUNT_DIFF, 'line count the check cannot read', id='overlong-hunk-count'),
    pytest.param(_CUT_BEFORE_HUNK_DIFF, 'carries no hunk and no marker', id='cut-before-any-hunk'),
    pytest.param(_CUT_AFTER_ONE_HUNK_DIFF, 'declares more lines than it carries', id='cut-after-one-hunk'),
    pytest.param(
        _WELL_FORMED_BLOCK + _MNEMONIC_DIFF,
        'cannot be split into one a/ b/ path',
        id='unsplittable-after-a-valid-block',
    ),
]


@pytest.mark.parametrize(('diff', 'detail_fragment'), _REFUSED_SHAPES)
def test_a_diff_the_parser_cannot_read_is_refused(tmp_path, capsys, diff, detail_fragment):
    """Each unreadable shape is the unrecognised-diff error, never a clean verdict."""
    code, payload = _run(tmp_path, _decisions(_entry('UA-002', _KEPT)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_UNRECOGNIZED
    assert detail_fragment in payload['detail']


@pytest.mark.parametrize(
    ('diff', 'decision_path', 'untouched', 'touched_not_reversed'),
    [
        pytest.param(_WELL_FORMED_BLOCK, 'src/parser.py', 1, 0, id='one-block'),
        pytest.param(_WELL_FORMED_TWO_HUNKS, 'src/parser.py', 1, 0, id='two-hunks'),
        pytest.param(
            _WELL_FORMED_BLOCK + _WELL_FORMED_BLOCK.replace('src/x.py', 'src/y.py'),
            'src/y.py',
            0,
            1,
            id='two-blocks',
        ),
    ],
)
def test_the_same_shapes_are_read_when_the_unreadable_part_is_absent(
    tmp_path, capsys, diff, decision_path, untouched, touched_not_reversed
):
    """The refusal is the unreadable shape's, not every diff's: the control parses."""
    check = {'kind': 'line_preserved', 'path': decision_path, 'value': _KEPT['value']}
    code, payload = _run(tmp_path, _decisions(_entry('UA-002', check)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['untouched_decided_path_count'] == untouched
    assert payload['touched_not_reversed_count'] == touched_not_reversed


def test_the_copy_refusal_control_without_copy_detection_is_read(tmp_path, capsys):
    """The same change without -C is a new-file block, not the copy refusal."""
    check = {'kind': 'line_absent', 'path': 'src/new.py', 'value': 'old'}
    code, payload = _run(
        tmp_path, _decisions(_entry('UA-025', check)), _COPY_DIFF_WITHOUT_COPY_DETECTION_CONTROL, capsys
    )

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['reversal_count'] == 1
    assert payload['findings'][0]['path'] == 'src/new.py'


def test_the_mnemonic_prefix_refusal_control_changes_only_the_prefix(tmp_path, capsys):
    """The same block with only c/w changed to a/b parses and finds the reversal."""
    check = {'kind': 'line_preserved', 'path': 'src/x.py', 'value': 'old'}
    decisions = _decisions(_entry('UA-026', check))
    refusal_code, refusal_payload = _run(tmp_path, decisions, _MNEMONIC_DIFF, capsys)
    control_code, control_payload = _run(tmp_path, decisions, _WELL_FORMED_BLOCK, capsys)

    assert _MNEMONIC_DIFF.replace('c/src/x.py', 'a/src/x.py').replace('w/src/x.py', 'b/src/x.py') == _WELL_FORMED_BLOCK
    assert refusal_code == control_code == 0
    assert refusal_payload['status'] == 'error'
    assert refusal_payload['error'] == rc.ERROR_DIFF_UNRECOGNIZED
    assert control_payload['status'] == 'success'
    assert control_payload['reversal_count'] == 1


_SEPARATORS = ['\x0b', '\x0c', '\x1c', '\x1d', '\x1e', '\x85', '\u2028', '\u2029', '\r']


def _fragmenting_diff(path: str, separator: str) -> str:
    """Build a one-file diff whose separator-carrying line sits before a later reversal."""
    return (
        f'diff --git a/{path} b/{path}\n'
        f'--- a/{path}\n'
        f'+++ b/{path}\n'
        '@@ -1,3 +1,2 @@\n'
        ' context\n'
        f'-old{separator}diff --git a/phantom.py b/phantom.py\n'
        '-keep-me\n'
        '+new\n'
    )


@pytest.mark.parametrize('separator', _SEPARATORS, ids=[repr(character) for character in _SEPARATORS])
def test_a_content_line_separator_is_refused(tmp_path, capsys, separator):
    """A separator on a non-final line is refused before its phantom block can swallow the reversal."""
    check = {'kind': 'line_preserved', 'path': 'src/sep.py', 'value': 'keep-me'}
    code, payload = _run(
        tmp_path, _decisions(_entry('UA-024', check)), _fragmenting_diff('src/sep.py', separator), capsys
    )

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_UNRECOGNIZED
    assert 'carries a line separator other than a newline' in payload['detail']


def test_the_same_content_line_without_a_separator_is_read(tmp_path, capsys):
    """The matched control reads the same diff and finds the later reversal."""
    check = {'kind': 'line_preserved', 'path': 'src/sep.py', 'value': 'keep-me'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-024', check)), _fragmenting_diff('src/sep.py', ''), capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['reversal_count'] == 1


_SPLITTABLE_COPY_DIFF = (
    'diff --git a/src/x.py b/src/x.py\nsimilarity index 100%\ncopy from src/x.py\ncopy to src/x.py\n'
)


def test_a_copy_line_in_a_splittable_block_is_refused(tmp_path, capsys):
    """The copy branch refuses a copy line even where the header itself would split."""
    code, payload = _run(tmp_path, _decisions(_entry('UA-002', _KEPT)), _SPLITTABLE_COPY_DIFF, capsys)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_UNRECOGNIZED
    assert 'carries a copy' in payload['detail']


_INVALID_HUNK_SHAPES = [
    pytest.param(
        '@@ -1,3 +1,3 @@\n a\n@@ -9,1 +9,1 @@\n b\n',
        'starts a new hunk before the previous one is complete',
        id='premature-second-hunk',
    ),
    pytest.param('@@ -1,1 +1,1 @@\n+a\n+b\n', 'more added lines', id='over-declared-added'),
    pytest.param('@@ -1,1 +1,1 @@\n-a\n-b\n', 'more removed lines', id='over-declared-removed'),
    pytest.param('@@ -1,1 +1,1 @@\n a\n b\n', 'more context lines', id='over-declared-context'),
    pytest.param(
        '@@ -1,2 +1,2 @@\n a\n?bad\n',
        'not a context, added, removed or no-newline line',
        id='unrecognised-hunk-line',
    ),
    pytest.param('@@ not two ranges @@\n', 'does not name its two line ranges', id='malformed-hunk-header'),
]


@pytest.mark.parametrize(('body', 'detail_fragment'), _INVALID_HUNK_SHAPES)
def test_an_invalid_hunk_is_refused(tmp_path, capsys, body, detail_fragment):
    """Every malformed hunk shape is the unrecognised-diff error with its own detail."""
    diff = 'diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n' + body
    code, payload = _run(tmp_path, _decisions(), diff, capsys)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_UNRECOGNIZED
    assert detail_fragment in payload['detail']


def test_a_no_newline_marker_does_not_break_its_hunk(tmp_path, capsys):
    """A '\\ No newline at end of file' marker consumes no declared line."""
    diff = (
        'diff --git a/src/x.py b/src/x.py\n'
        '--- a/src/x.py\n'
        '+++ b/src/x.py\n'
        '@@ -1,1 +1,1 @@\n'
        '-old\n'
        '\\ No newline at end of file\n'
        '+new\n'
        '\\ No newline at end of file\n'
    )
    check = {'kind': 'line_preserved', 'path': 'src/x.py', 'value': 'old'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-016', check)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['reversal_count'] == 1


def test_a_blank_context_line_consumes_its_declared_lines(tmp_path, capsys):
    """diff.suppressBlankEmpty writes a blank context line as an empty line, not as a space."""
    diff = 'diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n@@ -1,3 +1,3 @@\n a\n\n-old\n+new\n'
    check = {'kind': 'line_preserved', 'path': 'src/x.py', 'value': 'old'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-018', check)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['reversal_count'] == 1


def test_a_blank_context_line_beyond_the_declared_bounds_is_refused(tmp_path, capsys):
    """A blank context line obeys the same bounds as its space-prefixed form."""
    diff = 'diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n@@ -0,0 +1,2 @@\n+a\n\n+b\n'
    code, payload = _run(tmp_path, _decisions(), diff, capsys)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_UNRECOGNIZED
    assert 'more context lines' in payload['detail']


def test_a_trailing_blank_line_after_a_complete_hunk_is_tolerated(tmp_path, capsys):
    """A benign blank line after a complete hunk is not a malformed hunk."""
    diff = _modify('src/x.py', ('keep',), ('gone',)) + '\n'
    check = {'kind': 'line_preserved', 'path': 'src/x.py', 'value': 'keep'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-023', check)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['reversal_count'] == 1


_MARKER_ONLY_BLOCKS = [
    pytest.param(
        'diff --git a/src/new.py b/src/new.py\n'
        'new file mode 100644\n'
        'index 0000000000000000000000000000000000000000..e69de29bb2d1d6434b8b29ae775ad8c2e48c5391\n',
        'src/new.py',
        0,
        id='new-empty-file',
    ),
    pytest.param(
        'diff --git a/src/tool.sh b/src/tool.sh\nold mode 100644\nnew mode 100755\n',
        'src/tool.sh',
        0,
        id='mode-only',
    ),
    pytest.param(
        'diff --git a/src/gone.py b/src/gone.py\n'
        'deleted file mode 100644\n'
        'index e69de29bb2d1d6434b8b29ae775ad8c2e48c5391..0000000000000000000000000000000000000000\n',
        'src/gone.py',
        1,
        id='deleted-empty-file',
    ),
]


@pytest.mark.parametrize(('diff', 'path', 'reversals'), _MARKER_ONLY_BLOCKS)
def test_a_block_with_a_no_hunk_marker_is_read(tmp_path, capsys, diff, path, reversals):
    """A created, mode-only or deleted-empty block carries no hunk and is still classified."""
    check = {'kind': 'path_preserved', 'path': path}
    code, payload = _run(tmp_path, _decisions(_entry('UA-019', check)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['checkable_count'] == 1
    assert payload['reversal_count'] == reversals
    assert payload['touched_not_reversed_count'] == 1 - reversals


def test_an_empty_diff_is_a_clean_no_op(tmp_path, capsys):
    """A task that changed nothing is a clean outcome, not a refusal."""
    check = {'kind': 'line_preserved', 'path': 'src/x.py', 'value': 'keep'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-020', check)), '', capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['untouched_decided_path_count'] == 1


def test_a_crlf_diff_is_read(tmp_path, capsys):
    """A CRLF line ending is one line ending, so it neither fragments nor is refused."""
    check = {'kind': 'line_preserved', 'path': 'src/x.py', 'value': 'keep'}
    diff = _modify('src/x.py', ('keep',), ('gone',)).replace('\n', '\r\n')
    code, payload = _run(tmp_path, _decisions(_entry('UA-021', check)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['reversal_count'] == 1


def test_a_hunk_header_without_counts_declares_one_line_each(tmp_path, capsys):
    """A bare ``@@ -1 +1 @@`` range declares one line on each side."""
    diff = 'diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n@@ -1 +1 @@\n-old\n+new\n'
    check = {'kind': 'line_preserved', 'path': 'src/x.py', 'value': 'old'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-022', check)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['reversal_count'] == 1


def test_invalid_utf8_diff_is_a_structured_error(tmp_path, capsys):
    """Non-UTF-8 diff bytes yield the structured unreadable error, not a traceback."""
    decisions_path = tmp_path / 'decisions.json'
    decisions_path.write_text(json.dumps(_decisions()), encoding='utf-8')
    diff_path = tmp_path / 'changes.patch'
    diff_path.write_bytes(b'diff --git a/x b/x\n\xff\xfe\n')

    code = rc.main(['check', '--decisions', str(decisions_path), '--diff', str(diff_path)])
    payload = parse_toon(capsys.readouterr().out)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_UNREADABLE


# ---------------------------------------------------------------------------
# Directory decision paths
# ---------------------------------------------------------------------------


def test_directory_path_preserved_reversal_when_every_base_file_is_deleted(tmp_path, capsys):
    """Rewritten reason: the old prefix test read only changed files; a whole-directory decision needs the base tree.

    Every file the directory holds at the base is deleted, so the reversal is decided from the
    whole base directory.
    """
    repo, head = _base_repo(tmp_path, {'src/pkg/a.py': 'a = 1\n', 'src/pkg/sub/b.py': 'b = 2\n'})
    check = {'kind': 'path_preserved', 'path': 'src/pkg'}
    diff = _delete('src/pkg/a.py', ('a = 1',)) + _delete('src/pkg/sub/b.py', ('b = 2',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-030', check)), diff, capsys, base_ref=head, repo_root=repo)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['verdict'] == 'reversal'
    assert isinstance(payload['worktree_digest'], str) and len(payload['worktree_digest']) == 64
    assert payload['checkable_count'] == 1
    assert payload['untouched_decided_path_count'] == 0
    assert payload['touched_not_reversed_count'] == 0
    assert payload['reversal_count'] == 1
    assert payload['not_checkable'] == []
    assert payload['findings'][0]['decision'] == 'UA-030'
    assert payload['findings'][0]['path'] == 'src/pkg'
    assert 'deleted every base file' in payload['findings'][0]['detail']
    assert payload['decision_verdicts'][0]['verdict'] == 'reversal'


def test_one_deleted_file_of_a_directory_that_keeps_others_is_touched_not_reversed(tmp_path, capsys):
    """Edge: deleting one file of a directory that keeps others is touched-not-reversed; deleting every file is the control."""
    repo, head = _base_repo(tmp_path, {'src/pkg/a.py': 'a = 1\n', 'src/pkg/b.py': 'b = 1\n'})
    check = {'kind': 'path_preserved', 'path': 'src/pkg'}
    keeps_others = _delete('src/pkg/a.py', ('a = 1',))
    every_deleted = keeps_others + _delete('src/pkg/b.py', ('b = 1',))

    code, kept = _run(
        tmp_path, _decisions(_entry('UA-036', check)), keeps_others, capsys, base_ref=head, repo_root=repo
    )
    control_code, control = _run(
        tmp_path, _decisions(_entry('UA-036', check)), every_deleted, capsys, base_ref=head, repo_root=repo
    )

    assert code == control_code == 0
    assert kept['status'] == 'success'
    assert kept['checkable_count'] == 1
    assert kept['touched_not_reversed_count'] == 1
    assert kept['reversal_count'] == 0
    assert kept['not_checkable'] == []
    assert kept['findings'] == []
    assert kept['decision_verdicts'][0]['verdict'] == 'touched_not_reversed'
    assert 'without deleting every base file' in kept['decision_verdicts'][0]['detail']
    assert control['reversal_count'] == 1
    assert control['decision_verdicts'][0]['verdict'] == 'reversal'


def test_directory_path_preserved_control_with_one_file_changed_is_not_reversed(tmp_path, capsys):
    """The matched control: changing one file under the directory without deleting every changed file is not reversed."""
    check = {'kind': 'path_preserved', 'path': 'src/pkg'}
    diff = _modify('src/pkg/a.py', ('a = 1',), ('a = 2',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-031', check)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['checkable_count'] == 1
    assert payload['untouched_decided_path_count'] == 0
    assert payload['touched_not_reversed_count'] == 1
    assert payload['reversal_count'] == 0
    assert payload['not_checkable'] == []
    assert payload['findings'] == []


def test_a_replacement_file_clears_a_prior_deletion_of_the_same_path(tmp_path, capsys):
    """A creation block after a deletion block for the same path leaves the path present, not deleted."""
    repo, head = _base_repo(tmp_path, {'src/link': 'target\n'})
    diff = (
        'diff --git a/src/link b/src/link\n'
        'deleted file mode 120000\n'
        'index 1111111111111111111111111111111111111111..0000000000000000000000000000000000000000\n'
        '--- a/src/link\n'
        '+++ /dev/null\n'
        '@@ -1,1 +0,0 @@\n'
        '-target\n'
        'diff --git a/src/link b/src/link\n'
        'new file mode 100644\n'
        'index 0000000000000000000000000000000000000000..2222222222222222222222222222222222222222\n'
        '--- /dev/null\n'
        '+++ b/src/link\n'
        '@@ -0,0 +1,1 @@\n'
        '+replacement\n'
    )
    check = {'kind': 'path_preserved', 'path': 'src'}
    code, payload = _run(tmp_path, _decisions(_entry('UA-037', check)), diff, capsys, base_ref=head, repo_root=repo)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['checkable_count'] == 1
    assert payload['touched_not_reversed_count'] == 1
    assert payload['reversal_count'] == 0
    assert payload['findings'] == []


def test_a_directory_with_an_added_file_and_no_base_is_not_checkable(tmp_path, capsys):
    """Without a base the diff cannot establish that a new file proves a base file survived; the readable base is the control."""
    check = {'kind': 'path_preserved', 'path': 'src/pkg'}
    new_file = (
        'diff --git a/src/pkg/b.py b/src/pkg/b.py\n'
        'new file mode 100644\n'
        'index 0000000000000000000000000000000000000000..1111111111111111111111111111111111111111\n'
        '--- /dev/null\n'
        '+++ b/src/pkg/b.py\n'
        '@@ -0,0 +1,1 @@\n'
        '+b = 1\n'
    )
    diff = _delete('src/pkg/a.py', ('a = 1',)) + new_file

    code, payload = _run(tmp_path, _decisions(_entry('UA-052', check)), diff, capsys)
    repo, head = _base_repo(tmp_path, {'src/pkg/a.py': 'a = 1\n'})
    control_code, control = _run(
        tmp_path, _decisions(_entry('UA-052', check)), diff, capsys, base_ref=head, repo_root=repo
    )

    assert code == control_code == 0
    assert payload['not_checkable'] == ['UA-052']
    assert payload['reversal_count'] == 0
    assert control['reversal_count'] == 1


def test_base_tree_lookup_is_root_relative_from_a_subdirectory(tmp_path, capsys):
    """--full-tree keeps both base queries root-relative when --repo-root names a subdirectory."""
    repo, head = _base_repo(tmp_path, {'src/pkg/a.py': 'a = 1\n', 'sub/src/pkg/b.py': 'b = 1\n'})
    sub = repo / 'sub'
    check = {'kind': 'path_preserved', 'path': 'src/pkg'}
    diff = _delete('src/pkg/a.py', ('a = 1',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-053', check)), diff, capsys, base_ref=head, repo_root=sub)

    assert code == 0
    assert payload['reversal_count'] == 1
    assert payload['findings'][0]['path'] == 'src/pkg'


def test_directory_path_preserved_control_with_mixed_delete_and_change_is_not_reversed(tmp_path, capsys):
    """Deleting one file and changing another under the directory is not a reversal of the directory."""
    check = {'kind': 'path_preserved', 'path': 'src/pkg'}
    diff = _delete('src/pkg/a.py', ('a = 1',)) + _modify('src/pkg/b.py', ('b = 1',), ('b = 2',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-036', check)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['checkable_count'] == 1
    assert payload['untouched_decided_path_count'] == 0
    assert payload['touched_not_reversed_count'] == 1
    assert payload['reversal_count'] == 0
    assert payload['not_checkable'] == []
    assert payload['findings'] == []


def test_directory_path_preserved_untouched_is_untouched(tmp_path, capsys):
    """A diff that changes nothing under the directory leaves the decided path untouched."""
    check = {'kind': 'path_preserved', 'path': 'src/pkg'}
    diff = _modify('src/other.py', ('a',), ('b',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-032', check)), diff, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['checkable_count'] == 1
    assert payload['untouched_decided_path_count'] == 1
    assert payload['touched_not_reversed_count'] == 0
    assert payload['reversal_count'] == 0
    assert payload['not_checkable'] == []


@pytest.mark.parametrize('spelled', ['src/pkg', 'src/pkg/', './src/pkg/'])
def test_directory_path_trailing_slash_spelling_matches_the_same_directory(tmp_path, capsys, spelled):
    """Rewritten reason: the old parametrization pinned a single deleted file as a reversal and ``src/pkg//`` as matching.

    The whole-directory decision now reads the base tree, and a doubled slash is a spelling
    that normalizes to no key, so only the single-trailing and ``./`` spellings remain here.
    """
    repo, head = _base_repo(tmp_path, {'src/pkg/a.py': 'a = 1\n'})
    check = {'kind': 'path_preserved', 'path': spelled}
    diff = _delete('src/pkg/a.py', ('a = 1',))
    code, payload = _run(tmp_path, _decisions(_entry('UA-034', check)), diff, capsys, base_ref=head, repo_root=repo)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['checkable_count'] == 1
    assert payload['untouched_decided_path_count'] == 0
    assert payload['touched_not_reversed_count'] == 0
    assert payload['reversal_count'] == 1
    assert payload['not_checkable'] == []
    assert payload['findings'][0]['path'] == 'src/pkg'


@pytest.mark.parametrize(
    'spelled', ['.', '/src/pkg', 'src//pkg', 'src/pkg//', '././src/pkg', 'src/./pkg', 'src/../pkg']
)
def test_spellings_that_normalize_to_no_key_are_not_checkable(tmp_path, capsys, spelled):
    """Edge: a path spelling that normalizes to no key is not_checkable, never an untouched pass; the canonical spelling is the matched control."""
    repo, head = _base_repo(tmp_path, {'src/pkg/a.py': 'a = 1\n'})
    diff = _delete('src/pkg/a.py', ('a = 1',))
    code, payload = _run(
        tmp_path,
        _decisions(_entry('UA-034', {'kind': 'path_preserved', 'path': spelled})),
        diff,
        capsys,
        base_ref=head,
        repo_root=repo,
    )
    control_code, control = _run(
        tmp_path,
        _decisions(_entry('UA-034', {'kind': 'path_preserved', 'path': 'src/pkg'})),
        diff,
        capsys,
        base_ref=head,
        repo_root=repo,
    )

    assert code == control_code == 0
    assert payload['status'] == 'success'
    assert payload['not_checkable'] == ['UA-034']
    assert payload['not_checkable_count'] == 1
    assert payload['checkable_count'] == 0
    assert payload['untouched_decided_path_count'] == 0
    assert payload['touched_not_reversed_count'] == 0
    assert payload['reversal_count'] == 0
    assert control['reversal_count'] == 1
    assert control['not_checkable'] == []
    assert control['not_checkable_count'] == 0


def test_directory_whose_base_contents_cannot_be_read_is_not_checkable(tmp_path, capsys):
    """Edge: a directory whose base contents cannot be read is not_checkable, never a pass; the readable base is the matched control."""
    repo, head = _base_repo(tmp_path, {'src/pkg/a.py': 'a = 1\n'})
    check = {'kind': 'path_preserved', 'path': 'src/pkg'}
    diff = _delete('src/pkg/a.py', ('a = 1',))

    code, unreadable = _run(
        tmp_path,
        _decisions(_entry('UA-050', check)),
        diff,
        capsys,
        base_ref='deadbeefdeadbeefdeadbeefdeadbeefdeadbeef',
        repo_root=repo,
    )
    control_code, readable = _run(
        tmp_path, _decisions(_entry('UA-050', check)), diff, capsys, base_ref=head, repo_root=repo
    )

    assert code == control_code == 0
    assert unreadable['status'] == 'success'
    assert unreadable['not_checkable'] == ['UA-050']
    assert unreadable['checkable_count'] == 0
    assert unreadable['reversal_count'] == 0
    assert unreadable['untouched_decided_path_count'] == 0
    assert readable['not_checkable'] == []
    assert readable['reversal_count'] == 1


def test_a_directory_replaced_by_a_file_of_the_same_name_is_a_reversal(tmp_path, capsys):
    """Edge: a directory replaced by a file of the same name is a reversal (the directory is gone); a file at another name is the matched control."""
    repo, head = _base_repo(tmp_path, {'src/pkg/a.py': 'a = 1\n'})
    check = {'kind': 'path_preserved', 'path': 'src/pkg'}

    def _new_file(path: str) -> str:
        return (
            f'diff --git a/{path} b/{path}\n'
            'new file mode 100644\n'
            'index 0000000000000000000000000000000000000000..1111111111111111111111111111111111111111\n'
            '--- /dev/null\n'
            f'+++ b/{path}\n'
            '@@ -0,0 +1,1 @@\n'
            '+now a file\n'
        )

    replaced = _delete('src/pkg/a.py', ('a = 1',)) + _new_file('src/pkg')
    control_diff = _delete('src/pkg/a.py', ('a = 1',)) + _new_file('src/other')
    code, payload = _run(tmp_path, _decisions(_entry('UA-051', check)), replaced, capsys, base_ref=head, repo_root=repo)
    control_code, control = _run(
        tmp_path, _decisions(_entry('UA-051', check)), control_diff, capsys, base_ref=head, repo_root=repo
    )

    assert code == control_code == 0
    assert payload['reversal_count'] == 1
    assert payload['findings'][0]['path'] == 'src/pkg'
    assert 'replaced the preserved directory src/pkg with a file' in payload['findings'][0]['detail']
    assert control['reversal_count'] == 1
    assert 'deleted every base file' in control['findings'][0]['detail']

    no_base_code, no_base = _run(tmp_path, _decisions(_entry('UA-051', check)), replaced, capsys)
    assert no_base_code == 0
    assert no_base['not_checkable'] == ['UA-051']
    assert no_base['reversal_count'] == 0


def test_a_file_path_decision_keeps_exact_file_behaviour(tmp_path, capsys):
    """A path matching a changed file is that file and does not act as a prefix of a longer name."""
    check = {'kind': 'path_preserved', 'path': 'src/keep.py'}
    decisions = _decisions(_entry('UA-035', check))
    exact_code, exact_payload = _run(tmp_path, decisions, _delete('src/keep.py', ('KEEP = 1',)), capsys)
    longer_code, longer_payload = _run(tmp_path, decisions, _delete('src/keep.py.bak', ('KEEP = 1',)), capsys)

    assert exact_code == longer_code == 0
    assert exact_payload['status'] == 'success'
    assert exact_payload['checkable_count'] == 1
    assert exact_payload['reversal_count'] == 1
    assert exact_payload['findings'][0]['path'] == 'src/keep.py'
    assert longer_payload['status'] == 'success'
    assert longer_payload['checkable_count'] == 1
    assert longer_payload['untouched_decided_path_count'] == 1
    assert longer_payload['reversal_count'] == 0


@pytest.mark.parametrize(
    ('kind', 'value', 'removed', 'added'),
    [
        ('line_preserved', 'keep-me', ('keep-me',), ('changed',)),
        ('line_absent', 'forbidden', ('old',), ('forbidden',)),
    ],
    ids=['line-preserved', 'line-absent'],
)
def test_a_line_decision_over_a_directory_path_is_not_checkable(tmp_path, capsys, kind, value, removed, added):
    """A line kind over a directory path has no lines of its own, so it is not_checkable; the file path control is read."""
    directory_check = {'kind': kind, 'path': 'src/pkg', 'value': value}
    file_check = {'kind': kind, 'path': 'src/pkg/a.py', 'value': value}
    diff = _modify('src/pkg/a.py', removed, added)
    directory_code, directory_payload = _run(tmp_path, _decisions(_entry('UA-040', directory_check)), diff, capsys)
    file_code, file_payload = _run(tmp_path, _decisions(_entry('UA-041', file_check)), diff, capsys)

    assert directory_code == file_code == 0
    assert directory_payload['status'] == 'success'
    assert directory_payload['not_checkable'] == ['UA-040']
    assert directory_payload['checkable_count'] == 0
    assert directory_payload['untouched_decided_path_count'] == 0
    assert directory_payload['touched_not_reversed_count'] == 0
    assert directory_payload['reversal_count'] == 0
    assert file_payload['status'] == 'success'
    assert file_payload['not_checkable'] == []
    assert file_payload['checkable_count'] == 1
    assert file_payload['reversal_count'] == 1


# ---------------------------------------------------------------------------
# The documented producer recipe
# ---------------------------------------------------------------------------


def test_documented_recipe_reads_a_mnemonic_prefix_repository(tmp_path, capsys):
    """The pinned-prefix recipe reads a repository whose diff.mnemonicPrefix is on."""
    repo = tmp_path / 'repo'
    repo.mkdir()
    inherited_git_locations = {
        'GIT_DIR',
        'GIT_WORK_TREE',
        'GIT_INDEX_FILE',
        'GIT_COMMON_DIR',
        'GIT_OBJECT_DIRECTORY',
        'GIT_ALTERNATE_OBJECT_DIRECTORIES',
    }
    isolated_env = {key: value for key, value in os.environ.items() if key not in inherited_git_locations}
    isolated_env.update(
        {
            'GIT_CONFIG_GLOBAL': os.devnull,
            'GIT_CONFIG_SYSTEM': os.devnull,
            'GIT_CONFIG_NOSYSTEM': '1',
        }
    )

    def _git(*arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ['git', *arguments], cwd=repo, check=True, capture_output=True, text=True, env=isolated_env
        )

    _git('init', '-q')
    _git('config', 'user.email', 'test@example.com')
    _git('config', 'user.name', 'Test')
    _git('config', 'diff.mnemonicPrefix', 'true')
    (repo / '.gitattributes').write_text('notes.txt diff=notesdriver\n', encoding='utf-8')
    notes = repo / 'notes.txt'
    notes.write_text('raw old\n', encoding='utf-8')
    (repo / 'old_name.py').write_text('RENAMED = 1\n', encoding='utf-8')
    target = repo / 'parser.py'
    target.write_text('def parse_legacy(self):\n', encoding='utf-8')
    _git('add', '.gitattributes', 'notes.txt', 'old_name.py', 'parser.py')
    _git('commit', '-q', '-m', 'init')
    first_commit = _git('rev-parse', 'HEAD').stdout.strip()
    _git('update-index', '--add', '--cacheinfo', f'160000,{first_commit},sub')
    _git('commit', '-q', '-m', 'add submodule')
    second_commit = _git('rev-parse', 'HEAD').stdout.strip()
    _git('update-index', '--cacheinfo', f'160000,{second_commit},sub')
    target.write_text('def parse(self):\n', encoding='utf-8')
    notes.write_text('raw new\n', encoding='utf-8')
    _git('mv', 'old_name.py', 'new_name.py')

    mnemonic = _git('diff', '--no-renames', 'HEAD').stdout
    assert 'diff --git c/parser.py w/parser.py\n' in mnemonic

    _git('config', 'color.ui', 'always')
    _git('config', 'diff.external', 'true')
    _git('config', 'diff.notesdriver.textconv', 'echo TEXTCONV')
    _git('config', 'diff.submodule', 'log')
    head = _git('rev-parse', 'HEAD').stdout.strip()
    pinned = _documented_diff(repo, head, tmp_path / 'pinned.patch')

    assert '\x1b[' not in pinned
    assert 'diff --git a/parser.py b/parser.py\n' in pinned
    assert 'TEXTCONV' not in pinned
    assert '-raw old' in pinned
    assert '+raw new' in pinned
    assert 'rename from old_name.py' not in pinned
    assert 'diff --git a/old_name.py b/old_name.py\n' in pinned
    assert 'diff --git a/new_name.py b/new_name.py\n' in pinned
    assert 'Submodule sub ' not in pinned
    assert 'Subproject commit' in pinned
    object_id_width = len(first_commit)
    assert (
        re.search(
            rf'^index ([0-9a-f]{{{object_id_width}}})\.\.([0-9a-f]{{{object_id_width}}})',
            pinned,
            re.MULTILINE,
        )
        is not None
    )

    check = {'kind': 'line_preserved', 'path': 'parser.py', 'value': 'def parse_legacy('}
    code, payload = _run(tmp_path, _decisions(_entry('UA-015', check)), pinned, capsys)

    assert code == 0
    assert payload['status'] == 'success'
    assert payload['reversal_count'] == 1
    assert payload['findings'][0]['path'] == 'parser.py'


# ---------------------------------------------------------------------------
# Recorded check on an approved decision (deliverable 2)
# ---------------------------------------------------------------------------


def test_a_recorded_check_is_checkable_and_an_unrecorded_decision_is_not_checkable(tmp_path, capsys):
    """A decision with a recorded check is checkable; the unrecorded decision is visible in not_checkable; the recorded control is clean."""
    recorded = _entry('UA-060', {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'})
    unrecorded = _entry('UA-061')
    control_recorded = _entry('UA-061', {'kind': 'line_preserved', 'path': 'src/other.py', 'value': 'keep-me'})
    diff = _modify('src/parser.py', ('keep-me',), ())

    code, payload = _run(tmp_path, _decisions(recorded, unrecorded), diff, capsys)
    control_code, control = _run(tmp_path, _decisions(recorded, control_recorded), diff, capsys)

    assert code == control_code == 0
    assert payload['status'] == 'success'
    assert payload['verdict'] == 'reversal'
    assert payload['checkable_count'] == 1
    assert payload['not_checkable'] == ['UA-061']
    assert payload['reversal_count'] == 1
    assert {row['decision']: row['verdict'] for row in payload['decision_verdicts']} == {
        'UA-060': 'reversal',
        'UA-061': 'not_checkable',
    }
    assert control['checkable_count'] == 2
    assert control['not_checkable'] == []
    assert control['reversal_count'] == 1
    assert control['verdict'] == 'reversal'


def test_verdict_word_for_no_decisions_clean_and_not_checkable(tmp_path, capsys):
    """The verdict word distinguishes none, clean and not_checkable for the closing finalize-step."""
    diff = _modify('src/parser.py', ('a',), ())
    no_decisions_code, no_decisions = _run(tmp_path, _decisions(), diff, capsys)
    clean_code, clean = _run(
        tmp_path,
        _decisions(_entry('UA-070', {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'zzz'})),
        diff,
        capsys,
    )
    not_checkable_code, not_checkable = _run(tmp_path, _decisions(_entry('UA-071')), diff, capsys)

    assert no_decisions_code == clean_code == not_checkable_code == 0
    assert no_decisions['verdict'] == 'none'
    assert clean['verdict'] == 'clean'
    assert not_checkable['verdict'] == 'not_checkable'


# ---------------------------------------------------------------------------
# The verdict record binds the check's own output (deliverable 1)
# ---------------------------------------------------------------------------


def test_check_emits_an_integrity_digested_verdict_record(tmp_path, capsys):
    """The check emits a verdict record whose own digest covers its fields and inputs."""
    decision = _entry('UA-080', {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'})
    diff = _modify('src/parser.py', ('other',), ())

    code, payload = _run(tmp_path, _decisions(decision), diff, capsys, verdict_out=tmp_path / 'verdict.json')

    assert code == 0
    record = payload['verdict_record']
    assert record['schema'] == 'reversal-verdict/1'
    assert record['status'] == 'clean'
    assert record['reversal_count'] == 0
    assert record['decision_ids'] == ['UA-080']
    assert record['diff_digest'] and record['decisions_digest']
    assert payload['verdict_digest'] == record['verdict_digest']
    assert verdict_record_digest(record) == record['verdict_digest']
    assert verdict_record_is_authentic(record)


def test_a_digest_of_one_run_paired_with_fields_of_another_is_not_authentic(tmp_path, capsys):
    """Changing a verdict field while keeping the emitted digest cancels authenticity."""
    diff = _modify('src/parser.py', ('other',), ())
    _code, payload = _run(
        tmp_path,
        _decisions(_entry('UA-081', {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'})),
        diff,
        capsys,
        verdict_out=tmp_path / 'verdict.json',
    )
    record = dict(payload['verdict_record'])
    record['status'] = 'reversal'
    record['reversal_count'] = 1

    assert payload['verdict_record']['verdict_digest'] == record['verdict_digest']
    assert not verdict_record_is_authentic(record)


def test_the_record_digest_covers_the_diff_and_decisions_bytes(tmp_path, capsys):
    """The same verdict over different diff bytes yields a different record digest."""
    decision = _entry('UA-082', {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'})
    diff_a = _modify('src/parser.py', ('other',), ())
    diff_b = _modify('src/parser.py', ('different',), ())
    decisions_dir = tmp_path / 'a'
    decisions_dir.mkdir()
    _code_a, payload_a = _run(decisions_dir, _decisions(decision), diff_a, capsys, verdict_out=decisions_dir / 'a.json')
    _code_b, payload_b = _run(tmp_path, _decisions(decision), diff_b, capsys, verdict_out=tmp_path / 'b.json')

    assert payload_a['verdict_record']['diff_digest'] != payload_b['verdict_record']['diff_digest']
    assert payload_a['verdict_record']['verdict_digest'] != payload_b['verdict_record']['verdict_digest']


def test_empty_diff_over_a_changed_tree_is_refused(tmp_path, capsys):
    """An empty diff cannot carry a clean verdict while the tree differs from the base."""
    repo, head = _base_repo(tmp_path, {'src/parser.py': 'keep-me\n'})
    (repo / 'src/parser.py').write_text('changed\n', encoding='utf-8')
    decision = _entry('UA-083', {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'})

    code, payload = _run(
        tmp_path,
        _decisions(decision),
        '',
        capsys,
        base_ref=head,
        repo_root=repo,
    )

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == 'diff_worktree_mismatch'


def test_diff_missing_an_untracked_file_is_refused(tmp_path, capsys):
    """A diff that never names an untracked file is refused rather than read as complete."""
    repo, head = _base_repo(tmp_path, {'src/parser.py': 'keep-me\n'})
    (repo / 'new.py').write_text('new = True\n', encoding='utf-8')
    decision = _entry('UA-084', {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'})

    code, payload = _run(
        tmp_path,
        _decisions(decision),
        '',
        capsys,
        base_ref=head,
        repo_root=repo,
    )

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == 'diff_incomplete'


def test_untracked_root_file_is_seen_from_a_subdirectory_repo_root(tmp_path, capsys):
    """An untracked file at the repository root is listed even when --repo-root names a subdirectory."""
    repo, head = _base_repo(tmp_path, {'src/parser.py': 'keep-me\n', 'sub/keep.txt': 'ok\n'})
    (repo / 'forbidden.txt').write_text('BAD\n', encoding='utf-8')
    sub = repo / 'sub'
    decision = _entry('UA-091', {'kind': 'line_absent', 'path': 'forbidden.txt', 'value': 'BAD'})

    code, payload = _run(tmp_path, _decisions(decision), '', capsys, base_ref=head, repo_root=sub)

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == 'diff_incomplete'


def _git_diff_text(repo: Path, head: str) -> str:
    from worktree_digest import _DIFF_FLAGS

    completed = subprocess.run(
        ['git', '-C', str(repo), *_DIFF_FLAGS, head],
        check=True,
        capture_output=True,
        text=True,
        env=_isolated_git_env(),
    )
    return completed.stdout


def test_a_non_empty_diff_captured_before_a_later_edit_is_refused(tmp_path, capsys):
    """A stale non-empty diff is refused; the fresh diff over the later tree is the matched control."""
    repo, head = _base_repo(tmp_path, {'src/parser.py': 'keep-me\na = 1\n'})
    (repo / 'src/parser.py').write_text('keep-me\na = 2\n', encoding='utf-8')
    old_diff = _git_diff_text(repo, head)
    assert old_diff
    (repo / 'src/parser.py').write_text('changed\na = 3\n', encoding='utf-8')
    fresh_diff = _git_diff_text(repo, head)
    decision = _entry('UA-085', {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'})

    code, stale = _run(
        tmp_path,
        _decisions(decision),
        old_diff,
        capsys,
        base_ref=head,
        repo_root=repo,
        verdict_out=tmp_path / 'stale-verdict.json',
    )
    control_code, control = _run(
        tmp_path,
        _decisions(decision),
        fresh_diff,
        capsys,
        base_ref=head,
        repo_root=repo,
        verdict_out=tmp_path / 'fresh-verdict.json',
    )

    assert code == control_code == 0
    assert stale['status'] == 'error'
    assert stale['error'] == 'diff_worktree_mismatch'
    assert control['status'] == 'success'
    assert control['verdict'] == 'reversal'


def test_a_stale_record_diff_over_a_reverted_tree_is_refused(tmp_path, capsys):
    """A stale diff over a clean tree is refused when emitting a verdict record."""
    repo, head = _base_repo(tmp_path, {'src/parser.py': 'keep-me\na = 1\n'})
    (repo / 'src/parser.py').write_text('keep-me\na = 2\n', encoding='utf-8')
    stale_diff = _git_diff_text(repo, head)
    (repo / 'src/parser.py').write_text('keep-me\na = 1\n', encoding='utf-8')
    decision = _entry('UA-086', {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'})

    code, payload = _run(
        tmp_path,
        _decisions(decision),
        stale_diff,
        capsys,
        base_ref=head,
        repo_root=repo,
        verdict_out=tmp_path / 'verdict.json',
    )

    assert code == 0
    assert payload['status'] == 'error'
    assert payload['error'] == 'diff_worktree_mismatch'


def test_confirmed_reading_ids_are_trimmed(tmp_path, capsys):
    """Whitespace around comma-separated confirmed-reading ids is trimmed."""
    decisions_path = tmp_path / 'decisions.json'
    decisions_path.write_text(json.dumps(_decisions(_entry('UA-090'))), encoding='utf-8')
    diff_path = tmp_path / 'changes.patch'
    diff_path.write_text(_modify('src/parser.py', ('a',), ()), encoding='utf-8')

    verdict_path = tmp_path / 'verdict.json'
    code = rc.main(
        [
            'check',
            '--decisions',
            str(decisions_path),
            '--diff',
            str(diff_path),
            '--confirmed-reading',
            ' UA-090 ',
            '--verdict-out',
            str(verdict_path),
        ]
    )
    payload = parse_toon(capsys.readouterr().out)

    assert code == 0
    assert payload['status'] == 'success'
    written = json.loads(verdict_path.read_text(encoding='utf-8'))
    assert written['confirmed_by_reading'] == ['UA-090']


def test_documented_diff_producer_refuses_an_invalid_base_ref(tmp_path, capsys):
    """The producer refuses a non-object-id base before any git call and leaves no output file."""
    output = tmp_path / 'diff.patch'
    code = rc.main(['diff', '--base-ref', 'HEAD', '--output', str(output)])
    payload = parse_toon(capsys.readouterr().out)

    assert code == 1
    assert payload['status'] == 'error'
    assert payload['error'] == rc.ERROR_DIFF_BASE_INVALID
    assert not output.exists()


def test_verdict_out_writes_the_emitted_record(tmp_path, capsys):
    """--verdict-out writes the same integrity-bound record the output carries."""
    verdict_path = tmp_path / 'verdict.json'
    decisions_path = tmp_path / 'decisions.json'
    decisions_path.write_text(json.dumps(_decisions()), encoding='utf-8')
    diff_path = tmp_path / 'changes.patch'
    diff_path.write_text(_modify('src/parser.py', ('a',), ()), encoding='utf-8')

    code = rc.main(
        [
            'check',
            '--decisions',
            str(decisions_path),
            '--diff',
            str(diff_path),
            '--verdict-out',
            str(verdict_path),
        ]
    )
    payload = parse_toon(capsys.readouterr().out)
    written = json.loads(verdict_path.read_text(encoding='utf-8'))

    assert code == 0
    assert written == payload['verdict_record']
    assert written['status'] == 'none'
    assert verdict_record_is_authentic(written)


def test_multiline_statement_survives_the_echoed_verdict_record(tmp_path, capsys):
    """A multi-line statement round-trips through stdout as the exact record written to disk."""
    decision = {
        'id': 'UA-100',
        'statement': 'first line\nsecond line',
        'check': {'kind': 'line_preserved', 'path': 'src/parser.py', 'value': 'keep-me'},
    }
    verdict_path = tmp_path / 'verdict.json'

    code, payload = _run(
        tmp_path,
        _decisions(decision),
        _modify('src/parser.py', ('other',), ()),
        capsys,
        verdict_out=verdict_path,
    )

    written = json.loads(verdict_path.read_text(encoding='utf-8'))
    assert code == 0
    assert payload['verdict_record'] == written
    assert payload['verdict_record']['decision_bindings'][0]['statement'] == 'first line\nsecond line'
    assert verdict_record_is_authentic(payload['verdict_record'])
