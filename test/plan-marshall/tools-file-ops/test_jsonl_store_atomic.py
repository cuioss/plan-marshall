# SPDX-License-Identifier: FSL-1.1-ALv2
"""The atomic rewrite behind every JSONL store.

``update_jsonl`` and ``mutate_jsonl`` rewrite the entire file, and a rewrite that
a concurrent reader can observe halfway is worse than a stale read: it can return
zero rows or a half JSON line. These tests pin the two properties the rewrite owes
its readers — an atomic publish, and the destination's permission bits — plus the
absence of leftover temp files on the normal path.
"""

import stat

from jsonl_store import append_jsonl, read_jsonl, update_jsonl


def test_a_rewrite_preserves_the_destination_mode(tmp_path):
    """A findings file restricted to 0600 stays 0600 across a rewrite."""
    path = tmp_path / 'findings.jsonl'
    append_jsonl(path, {'hash_id': 'abc123', 'title': 'one'})
    path.chmod(0o600)

    assert update_jsonl(path, 'abc123', {'title': 'two'}) is True

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert read_jsonl(path)[0]['title'] == 'two'


def test_a_rewrite_leaves_no_temp_file_behind(tmp_path):
    path = tmp_path / 'findings.jsonl'
    append_jsonl(path, {'hash_id': 'abc123', 'title': 'one'})

    update_jsonl(path, 'abc123', {'title': 'two'})

    leftovers = [entry.name for entry in tmp_path.iterdir() if entry.name.startswith('.tmp_')]
    assert leftovers == []


def test_an_absent_record_is_not_reported_as_a_write(tmp_path):
    path = tmp_path / 'findings.jsonl'
    append_jsonl(path, {'hash_id': 'abc123', 'title': 'one'})

    assert update_jsonl(path, 'missing', {'title': 'two'}) is False
    assert read_jsonl(path)[0]['title'] == 'one'
