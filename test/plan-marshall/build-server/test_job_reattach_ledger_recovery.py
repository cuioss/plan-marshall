# SPDX-License-Identifier: FSL-1.1-ALv2
"""The build client's job re-attach path over a corrupted ledger.

``_latest_job_id_for_plan`` recovers the in-flight build's id from the durable
``kind=job`` rows after a session loses it. One malformed INTERIOR line must not
make that recovery impossible for good, while a torn TAIL — which may BE the newest
row — still refuses, because a prefix cannot be answered as the whole file.
"""

from pathlib import Path

from conftest import load_script_module

client = load_script_module('plan-marshall', 'build-server-client', 'build_server.py', '_build_server_client_reattach')

_PLAN = 'reattach-plan'


def _bind_ledger(monkeypatch, ledger: Path) -> None:
    """Point the client's recovery read at ``ledger`` without a second reader copy."""
    real = client.read_entries_recovering
    monkeypatch.setattr(client, 'read_entries_recovering', lambda **kwargs: real(ledger, **kwargs))


def test_the_latest_job_id_is_recovered_through_a_malformed_interior_line(monkeypatch, tmp_path: Path) -> None:
    """A corrupt middle line cannot be newer than the valid row after it."""
    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_text(
        '{"kind": "job", "plan_id": "reattach-plan", "job_id": "old"}\n'
        'not json at all\n'
        '{"kind": "job", "plan_id": "reattach-plan", "job_id": "new"}\n',
        encoding='utf-8',
    )
    _bind_ledger(monkeypatch, ledger)

    assert client._latest_job_id_for_plan(_PLAN) == 'new'


def test_a_torn_final_line_still_refuses_recovery(monkeypatch, tmp_path: Path) -> None:
    """A torn tail may be the newest job, so recovery answers NOT_FOUND."""
    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_text(
        '{"kind": "job", "plan_id": "reattach-plan", "job_id": "old"}\n{"kind": "job", "plan_id": "reatt\n',
        encoding='utf-8',
    )
    _bind_ledger(monkeypatch, ledger)

    assert client._latest_job_id_for_plan(_PLAN) is None


def test_a_job_before_the_last_gap_is_not_recovered(monkeypatch, tmp_path: Path) -> None:
    """A malformed line may have been a newer job; an older match is not trusted."""
    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_text(
        '{"kind": "job", "plan_id": "reattach-plan", "job_id": "old"}\n'
        'not json at all\n'
        '{"kind": "job", "plan_id": "another-plan", "job_id": "foreign"}\n',
        encoding='utf-8',
    )
    _bind_ledger(monkeypatch, ledger)

    assert client._latest_job_id_for_plan(_PLAN) is None


def test_a_job_after_the_last_gap_is_recovered(monkeypatch, tmp_path: Path) -> None:
    """Recovery still works when the plan's newer job landed after the corruption."""
    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_text(
        '{"kind": "job", "plan_id": "reattach-plan", "job_id": "old"}\n'
        'not json at all\n'
        '{"kind": "job", "plan_id": "reattach-plan", "job_id": "new"}\n',
        encoding='utf-8',
    )
    _bind_ledger(monkeypatch, ledger)

    assert client._latest_job_id_for_plan(_PLAN) == 'new'


def test_a_clean_ledger_recovers_the_newest_job_for_the_plan(monkeypatch, tmp_path: Path) -> None:
    """The positive control: the newest matching job id wins."""
    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_text(
        '{"kind": "job", "plan_id": "reattach-plan", "job_id": "old"}\n'
        '{"kind": "job", "plan_id": "another-plan", "job_id": "foreign"}\n'
        '{"kind": "job", "plan_id": "reattach-plan", "job_id": "new"}\n',
        encoding='utf-8',
    )
    _bind_ledger(monkeypatch, ledger)

    assert client._latest_job_id_for_plan(_PLAN) == 'new'
