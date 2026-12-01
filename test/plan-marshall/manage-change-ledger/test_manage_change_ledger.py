#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2

"""Unit tests for the unified ``manage-change-ledger`` CLI — the first-class
``worktree-sha`` + ``append`` + ``query`` API over the one append-only
change-ledger.
"""

from __future__ import annotations

from pathlib import Path

from _manage_change_ledger_fixtures import (
    _SCRIPT,
    _init_repo,
    _read_ledger,
    _run,
    env,
)

# ---------------------------------------------------------------------------
# The three wrapper-reported build fields: command / duration_seconds / outcome
# ---------------------------------------------------------------------------
#
# ``args`` and ``command`` are TWO LAYERS of one invocation and neither
# substitutes for the other: ``args`` is the executor argv the caller supplied,
# ``command`` is what the build wrapper resolved that argv into and actually
# ran. They are asserted TOGETHER on purpose — a record that collapsed the two
# into a single field would satisfy either assertion alone while making the
# other layer unrecoverable, so only the paired check can see the collapse.


def test_build_record_emits_command_duration_and_outcome_beside_args() -> None:
    """``build_record`` carries the wrapper's three facts WITHOUT losing ``args``."""
    import _ledger_core

    payload = {
        'status': 'success',
        'command': './pw verify plan-marshall',
        'duration_seconds': 12.5,
        'log_file': '/tmp/build.log',
    }

    record = _ledger_core.build_record(
        notation='plan-marshall:build-pyproject:pyproject_build',
        plan_id='my-plan',
        args='run --command-args "verify plan-marshall"',
        command='./pw verify plan-marshall',
        duration_seconds=12.5,
        outcome=payload,
        exit_code=0,
        status='success',
        worktree_sha='deadbeef',
        log_file='/tmp/build.log',
    )

    assert record['command'] == './pw verify plan-marshall'
    assert record['duration_seconds'] == 12.5
    assert record['outcome'] == payload
    # args is UNCHANGED: it still carries the EXECUTOR argv, not the resolved
    # command, so a reader can recover both layers from one row.
    assert record['args'] == 'run --command-args "verify plan-marshall"'
    assert record['args'] != record['command']


def test_build_record_defaults_the_optional_fields_to_none() -> None:
    """A payload-less writer still produces a COMPLETE row.

    A killed or crashed build has no parseable wrapper payload, and the CLI
    ``append`` verb (the second writer) has none by construction. Both must
    still land a row: the optional fields are keyword-only with a ``None``
    default rather than required, so no caller is forced to invent a value.
    ``command_args`` is ``None`` for a dispatch that carried no
    ``--command-args`` value.
    """
    import _ledger_core

    record = _ledger_core.build_record(
        notation='plan-marshall:build-pyproject:pyproject_build',
        plan_id='my-plan',
        args='run --command-args "verify plan-marshall"',
        exit_code=-1,
        status='killed',
        worktree_sha='deadbeef',
        log_file=None,
    )

    assert record['command'] is None
    assert record['command_args'] is None
    assert record['duration_seconds'] is None
    assert record['outcome'] is None
    assert record['args'] == 'run --command-args "verify plan-marshall"'


# ---------------------------------------------------------------------------
# The tree-identity pair: ABSENT means "recorded nothing", NULL means "tried
# and could not"
# ---------------------------------------------------------------------------
#
# The two tree keys describe the tree a build ran in. The freshness gate reads
# them by PRESENCE: an absent key is the legacy shape every pre-pair row carries
# and matches on the completion hash, while a present ``null`` is a FAILED
# capture — the one case where a mid-build rewrite would be invisible — and is
# refused. A writer that knows nothing about the tree therefore says nothing;
# presenting a null it cannot substantiate would halt the push gate for good.


def test_build_record_omits_the_tree_pair_when_the_writer_recorded_nothing() -> None:
    """No keyword argument means the writer never established the facts."""
    import _ledger_core

    record = _ledger_core.build_record(
        notation='plan-marshall:build-pyproject:pyproject_build',
        plan_id='my-plan',
        args='run --command-args "module-tests"',
        exit_code=0,
        status='success',
        worktree_sha='deadbeef',
        log_file=None,
    )

    assert 'worktree_root' not in record
    assert 'worktree_sha_at_dispatch' not in record
    assert record['worktree_sha'] == 'deadbeef'


def test_build_record_writes_an_explicit_null_for_a_fact_it_could_not_establish() -> None:
    """A caller that TRIED and failed keeps the key, with ``null``.

    That is the executor recorder's shape for an unresolvable root: the row must
    say "this build could not capture its tree", which the executor's caller
    expresses by passing the value it obtained — ``None``.
    """
    import _ledger_core

    record = _ledger_core.build_record(
        notation='plan-marshall:build-pyproject:pyproject_build',
        plan_id='my-plan',
        args='run',
        exit_code=0,
        status='success',
        worktree_sha=None,
        log_file=None,
        worktree_root=None,
        worktree_sha_at_dispatch=None,
    )

    assert record['worktree_root'] is None
    assert record['worktree_sha_at_dispatch'] is None


# ---------------------------------------------------------------------------
# The never-null plan_id contract, asserted at the CLI VERB
# ---------------------------------------------------------------------------


def test_ledger_core_constructors_declare_plan_id_as_required_str() -> None:
    """``build_record`` / ``job_record`` no longer accept ``str | None``.

    The clean break is asserted on the SIGNATURE rather than on behaviour: the
    ``| None`` union is removed outright (not deprecated), which is what makes a
    caller that still passes ``None`` a type error rather than a silently-null
    row. Behaviour-only assertions cannot see this, because Python would happily
    store the ``None`` either way.
    """
    import inspect

    import _ledger_core

    for constructor in (_ledger_core.build_record, _ledger_core.job_record):
        annotation = inspect.signature(constructor).parameters['plan_id'].annotation
        assert annotation == 'str', (
            f'{constructor.__name__} declares plan_id as {annotation!r}; the '
            'str | None union must be removed, not deprecated.'
        )


# ---------------------------------------------------------------------------
# query
# ---------------------------------------------------------------------------


def test_query_empty_ledger_returns_zero(env) -> None:
    # query against a ledger that was never written.
    result = env.run('query')

    # count 0, no entries.
    assert result.success, result.stderr
    data = result.toon()
    assert data['status'] == 'success'
    assert data['count'] == 0


def test_query_round_trips_both_kinds(env) -> None:
    # one build entry and one change entry.
    env.run(
        'append',
        '--kind',
        'build',
        '--notation',
        'n',
        '--exit-code',
        '0',
        '--status',
        'success',
    )
    env.run(
        'append',
        '--kind',
        'change',
        '--deliverable-id',
        '1',
        '--commit-sha',
        'sha1',
    )

    result = env.run('query')

    # both entries are read back.
    assert result.success, result.stderr
    data = result.toon()
    assert data['count'] == 2


def test_query_kind_filter(env) -> None:
    # two builds, one change.
    env.run('append', '--kind', 'build', '--notation', 'n1', '--exit-code', '0', '--status', 'success')
    env.run('append', '--kind', 'build', '--notation', 'n2', '--exit-code', '1', '--status', 'error')
    env.run('append', '--kind', 'change', '--deliverable-id', '1', '--commit-sha', 's')

    # filter to builds only.
    result = env.run('query', '--kind', 'build')

    data = result.toon()
    assert data['count'] == 2


def test_query_exit_code_filter(env) -> None:
    # a passing and a failing build.
    env.run('append', '--kind', 'build', '--notation', 'n1', '--exit-code', '0', '--status', 'success')
    env.run('append', '--kind', 'build', '--notation', 'n2', '--exit-code', '1', '--status', 'error')

    # filter to the failing build.
    result = env.run('query', '--exit-code', '1')

    # only the exit_code=1 entry matches.
    data = result.toon()
    assert data['count'] == 1


# ---------------------------------------------------------------------------
# worktree-sha verb — the first-class freshness API
# ---------------------------------------------------------------------------


def test_worktree_sha_matches_appended_entry(env) -> None:
    # capture the current tree's hash via the dedicated verb.
    sha_result = env.run('worktree-sha')
    assert sha_result.success, sha_result.stderr
    sha_data = sha_result.toon()
    assert sha_data['status'] == 'success'
    expected = sha_data['worktree_sha']
    assert expected

    # append a build entry against the same (unchanged) tree.
    append_result = env.run(
        'append',
        '--kind',
        'build',
        '--notation',
        'n',
        '--exit-code',
        '0',
        '--status',
        'success',
    )

    # writer and verb hash the same tree to the same value.
    assert append_result.toon()['worktree_sha'] == expected


def test_worktree_sha_honours_precomputed_value(env) -> None:
    # a caller that already holds the hash passes it verbatim.
    result = env.run(
        'append',
        '--kind',
        'build',
        '--notation',
        'n',
        '--exit-code',
        '0',
        '--status',
        'success',
        '--worktree-sha',
        'precomputed-sha-value',
    )

    # the stored hash is the supplied one (no recomputation).
    assert result.toon()['worktree_sha'] == 'precomputed-sha-value'
    assert _read_ledger(env.ledger_path)[0]['worktree_sha'] == 'precomputed-sha-value'


def test_worktree_sha_non_git_directory_errors(outside_repo_dir: Path) -> None:
    # run the verb in a plain non-git directory with an isolated base.
    # The cwd must be OUTSIDE the repo: pytest's tmp_path now roots under the
    # repo-local --basetemp, where the dir IS inside a git worktree and HEAD
    # would resolve instead of failing.
    from conftest import run_script

    plain = outside_repo_dir / 'plain'
    plain.mkdir()
    base = outside_repo_dir / 'base'
    base.mkdir()

    result = run_script(
        _SCRIPT,
        'worktree-sha',
        cwd=str(plain),
        env_overrides={'PLAN_BASE_DIR': str(base)},
    )

    # HEAD is unresolvable → structured error, code head_unresolvable.
    data = result.toon()
    assert data['status'] == 'error'
    assert data['error_code'] == 'head_unresolvable'


# ---------------------------------------------------------------------------
# The two readers over a ledger that is not valid UTF-8
# ---------------------------------------------------------------------------


def test_the_strict_reader_turns_a_non_utf8_byte_into_a_coded_refusal(tmp_path: Path) -> None:
    """A byte that is not valid UTF-8 is a failed READ, not a bare decode crash."""
    import _ledger_core
    import pytest

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "build", "status": "success"}\n\xff\xfe\n')

    with pytest.raises(_ledger_core.LedgerReadError) as excinfo:
        _ledger_core.read_entries_strict(ledger)

    assert 'could not be read whole' in str(excinfo.value)


def test_the_tolerant_reader_swallows_a_non_utf8_byte(tmp_path: Path) -> None:
    """The tolerant form answers what it decoded and never raises.

    A text-mode reader decodes a whole buffer before splitting lines, so a bad byte
    in the file's first chunk loses that chunk's rows as well: the answer is empty
    here. What the contract guarantees is that the failure is SWALLOWED — the strict
    reader is the one that turns it into a coded refusal.
    """
    import _ledger_core

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "build", "status": "success"}\n\xff\xfe\n')

    entries = _ledger_core.read_entries(ledger)

    assert entries == []


def test_the_strict_reader_refuses_a_torn_final_line(tmp_path: Path) -> None:
    """A partial append is unreadable newest evidence, not a line to skip."""
    import _ledger_core
    import pytest

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "build", "status": "success"}\n{"kind": "build", "status": "er\n')

    with pytest.raises(_ledger_core.LedgerReadError) as excinfo:
        _ledger_core.read_entries_strict(ledger)

    assert 'line 2' in str(excinfo.value)


def test_the_tolerant_reader_skips_a_torn_final_line(tmp_path: Path) -> None:
    """The tolerant form keeps the rows before the torn append (its documented contract)."""
    import _ledger_core

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "build", "status": "success"}\n{"kind": "build", "status": "er\n')

    entries = _ledger_core.read_entries(ledger)

    assert entries == [{'kind': 'build', 'status': 'success'}]


def test_the_strict_reader_refuses_a_json_line_that_is_not_an_object(tmp_path: Path) -> None:
    """A bare array or ``null`` is not a row, so a strict read cannot skip it."""
    import _ledger_core
    import pytest

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "build", "status": "success"}\n[1, 2]\nnull\n')

    with pytest.raises(_ledger_core.LedgerReadError) as excinfo:
        _ledger_core.read_entries_strict(ledger)

    assert 'line 2' in str(excinfo.value)
    assert 'not a JSON object' in str(excinfo.value)


def test_the_tolerant_reader_skips_a_json_line_that_is_not_an_object(tmp_path: Path) -> None:
    """The tolerant form keeps the objects and drops the non-rows."""
    import _ledger_core

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "build", "status": "success"}\n[1, 2]\nnull\n{"kind": "job"}\n')

    entries = _ledger_core.read_entries(ledger)

    assert entries == [{'kind': 'build', 'status': 'success'}, {'kind': 'job'}]


# ---------------------------------------------------------------------------
# The recovering reader — newest-row recovery over a corrupted interior line
# ---------------------------------------------------------------------------


def test_the_recovering_reader_skips_a_malformed_interior_line(tmp_path: Path) -> None:
    """A corrupt interior line cannot be newer than a valid row after it."""
    import _ledger_core

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "job", "job_id": "old"}\nnot json\n{"kind": "job", "job_id": "new"}\n')

    entries = _ledger_core.read_entries_recovering(ledger)

    assert entries == [{'kind': 'job', 'job_id': 'old'}, {'kind': 'job', 'job_id': 'new'}]


def test_the_recovering_reader_skips_a_non_object_interior_line(tmp_path: Path) -> None:
    """A bare array in the middle is not a row, and a later row is newer than it."""
    import _ledger_core

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "job", "job_id": "old"}\n[1, 2]\n{"kind": "job", "job_id": "new"}\n')

    entries = _ledger_core.read_entries_recovering(ledger)

    assert entries == [{'kind': 'job', 'job_id': 'old'}, {'kind': 'job', 'job_id': 'new'}]


def test_the_recovering_reader_refuses_a_malformed_final_line(tmp_path: Path) -> None:
    """A torn tail may BE the newest evidence, so recovery refuses it."""
    import _ledger_core
    import pytest

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "job", "job_id": "old"}\n{"kind": "job", "job_id": "ne\n')

    with pytest.raises(_ledger_core.LedgerReadError) as excinfo:
        _ledger_core.read_entries_recovering(ledger)

    assert 'line 2' in str(excinfo.value)


def test_the_recovering_reader_refuses_a_non_object_final_line(tmp_path: Path) -> None:
    """The final line being a non-row is still an unreadable newest row."""
    import _ledger_core
    import pytest

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "job", "job_id": "old"}\nnull\n')

    with pytest.raises(_ledger_core.LedgerReadError) as excinfo:
        _ledger_core.read_entries_recovering(ledger)

    assert 'line 2' in str(excinfo.value)
    assert 'not a JSON object' in str(excinfo.value)


def test_the_recovering_reader_ignores_trailing_blank_lines(tmp_path: Path) -> None:
    """A blank line after the last row does not move the tail onto it."""
    import _ledger_core
    import pytest

    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "job", "job_id": "old"}\nnot json\n\n')

    with pytest.raises(_ledger_core.LedgerReadError) as excinfo:
        _ledger_core.read_entries_recovering(ledger)

    assert 'line 2' in str(excinfo.value)
