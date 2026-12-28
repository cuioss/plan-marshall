#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The memory reserve as the control verbs set and report it.

Every test has a home of its own and is given the reading of the memory: the machine
has 3 000 MiB, of which 2 000 MiB are available, so the default reserve is 1 000 MiB.
"""

from __future__ import annotations

import _build_memory
import _machine_config
import pytest

from conftest import load_script_module, parse_ns

_SCRIPT = ('plan-marshall', 'manage-build-server', 'manage_build_server.py')

mbs = load_script_module(*_SCRIPT, register=False)

MIB = 1024 * 1024
GET = parse_ns(*_SCRIPT, 'config', 'get', register=False)
STATUS = parse_ns(*_SCRIPT, 'status', register=False)


def _set(*flags: str):
    return mbs.run_config_set(parse_ns(*_SCRIPT, 'config', 'set', *flags, register=False))


@pytest.fixture
def config(tmp_path, monkeypatch):
    """The machine config of an isolated home, on a machine with a known reading."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    reading = _build_memory.MemoryReading(2000 * MIB, 3000 * MIB)
    monkeypatch.setattr(_build_memory, 'read_memory', lambda _path=None: reading)
    return tmp_path / 'marshalld' / 'machine-config.json'


def _memory(report: dict) -> tuple:
    return (report['memory_rule'], report['memory_reserve_mb'], report['memory_reserve_source'])


def test_nothing_set_reports_the_default_share(config):
    report = mbs.run_config_get(GET)

    assert _memory(report) == ('in_effect', 1000, 'default')
    assert report['memory_available_mb'] == 2000


def test_the_reserve_is_set_and_the_cap_is_left_alone(config):
    _set('--max-slots', '4')

    report = _set('--memory-reserve-mb', '2500')

    assert report['status'] == 'success'
    assert _memory(report) == ('in_effect', 2500, 'machine_config')
    assert _machine_config.resolve_max_slots().value == 4


def test_the_cap_is_set_and_the_reserve_is_left_alone(config):
    _set('--memory-reserve-mb', '2500')

    report = _set('--max-slots', '4')

    assert (report['status'], report['max_slots']) == ('success', 4)
    assert _memory(report) == ('in_effect', 2500, 'machine_config')


def test_both_are_set_in_one_call(config):
    report = _set('--max-slots', '4', '--memory-reserve-mb', '0')

    assert (report['status'], report['max_slots']) == ('success', 4)
    assert _memory(report) == ('off', 0, 'machine_config')


def test_a_negative_reserve_is_refused_and_neither_setting_changes(config):
    """The control is the same call with a valid reserve, which changes both."""
    _set('--max-slots', '4', '--memory-reserve-mb', '2500')
    before = config.read_bytes()

    report = _set('--max-slots', '6', '--memory-reserve-mb', '-1')

    assert report['status'] == 'error'
    assert 'memory_reserve_mb must be a non-negative integer' in report['error']
    assert config.read_bytes() == before
    assert _set('--max-slots', '6', '--memory-reserve-mb', '1')['status'] == 'success'
    assert config.read_bytes() != before


@pytest.mark.parametrize('flags', [('--max-slots', '4'), ()], ids=['with-the-cap', 'control-the-reserve-alone'])
def test_a_reserve_that_cannot_be_stored_says_whether_the_cap_was(config, monkeypatch, flags):
    """The cap is written first, so the error of a call that set both names it as stored."""

    def fail(_megabytes: int) -> None:
        raise OSError('disk full')

    monkeypatch.setattr(mbs, 'write_memory_reserve', fail)

    report = _set(*flags, '--memory-reserve-mb', '2500')

    assert (report['status'], report['reason']) == ('error', 'machine_config_write_failed')
    assert report.get('max_slots_written') is (True if flags else None)
    assert _machine_config.resolve_max_slots().source == ('machine_config' if flags else 'default')


def test_a_call_that_names_no_setting_is_refused_and_writes_nothing(config):
    report = _set()

    assert report['status'] == 'error'
    assert '--memory-reserve-mb' in report['error']
    assert not config.exists()


def test_an_invalid_stored_reserve_is_named_and_can_be_repaired(config):
    config.parent.mkdir()
    config.write_text('{"version": 1, "build": {"queue": {"memory_reserve_mb": "much"}}}', encoding='utf-8')

    report = mbs.run_config_get(GET)

    assert _memory(report) == ('in_effect', 1000, 'invalid')
    assert 'memory_reserve_mb' in report['memory_reserve_detail']
    assert _memory(_set('--memory-reserve-mb', '300')) == ('in_effect', 300, 'machine_config')


@pytest.mark.parametrize(
    ('content', 'sources'),
    [(b'\xff\xfe{}', ('unreadable', 'unreadable')), (b'{}', ('default', 'default'))],
    ids=['not-utf-8', 'control-utf-8'],
)
def test_a_file_that_is_not_utf_8_is_unreadable_for_both_settings(config, content, sources):
    config.parent.mkdir()
    config.write_bytes(content)

    resolved = (_machine_config.resolve_max_slots(), _machine_config.resolve_memory_reserve())

    assert tuple(resolution.source for resolution in resolved) == sources
    assert all((resolution.detail is not None) is (resolution.source == 'unreadable') for resolution in resolved)


@pytest.mark.parametrize('flags', [('--max-slots', '4'), ('--memory-reserve-mb', '300')], ids=['cap', 'reserve'])
def test_a_file_that_is_not_utf_8_is_repaired_by_a_set(config, flags):
    config.parent.mkdir()
    config.write_bytes(b'\xff\xfe{}')

    report = _set(*flags)

    assert report['status'] == 'success'
    assert _machine_config.resolve_max_slots().source != 'unreadable'


def test_a_repository_config_that_is_not_utf_8_has_no_cap_to_report(tmp_path):
    """The control is the same file in UTF-8."""
    marshal = tmp_path / 'marshal.json'
    marshal.write_bytes(b'\xff\xfe{}')
    assert _machine_config.read_per_repo_max_slots(marshal) is None

    marshal.write_bytes(b'{"build": {"queue": {"max_slots": 3}}}')

    assert _machine_config.read_per_repo_max_slots(marshal) == 3


def test_status_reports_the_rule_of_the_running_server(config, monkeypatch):
    ping = {'status': 'ok', 'pid': 1, 'memory_rule': 'in_effect', 'memory_reserve_mb': 700, 'memory_available_mb': 90}
    monkeypatch.setattr(mbs, '_ping', lambda: ping)

    report = mbs.run_status(STATUS)

    assert (report['memory_rule'], report['memory_reserve_mb'], report['memory_available_mb']) == ('in_effect', 700, 90)


def test_status_names_where_the_reserve_of_the_running_server_came_from_and_why(config, monkeypatch):
    """The local setting is valid, so nothing here can come from it."""
    _set('--memory-reserve-mb', '300')
    reason = 'build.queue.memory_reserve_mb is "much"'
    ping = {'status': 'ok', 'pid': 1, 'memory_reserve_source': 'invalid', 'memory_reserve_detail': reason}
    monkeypatch.setattr(mbs, '_ping', lambda: ping)

    report = mbs.run_status(STATUS)

    assert (report['memory_reserve_source'], report['memory_reserve_detail']) == ('invalid', reason)


@pytest.mark.parametrize(('stored', 'has_detail'), [('"much"', True), ('300', False)], ids=['invalid', 'control-valid'])
def test_the_rule_reports_the_detail_of_a_reserve_that_is_not_in_effect(config, stored, has_detail):
    config.parent.mkdir()
    config.write_text(f'{{"version": 1, "build": {{"queue": {{"memory_reserve_mb": {stored}}}}}}}', encoding='utf-8')

    report = _build_memory.memory_rule().report()

    assert ('memory_reserve_detail' in report) is has_detail
    assert not has_detail or 'much' in report['memory_reserve_detail']


def test_status_of_an_older_server_says_unknown_and_not_the_local_rule(config, monkeypatch):
    monkeypatch.setattr(mbs, '_ping', lambda: {'status': 'ok', 'pid': 1})

    report = mbs.run_status(STATUS)

    assert (report['memory_rule'], report['memory_reserve_mb']) == ('unknown', 'unknown')


def test_status_without_a_server_reports_the_rule_an_in_process_build_meets(config, monkeypatch):
    monkeypatch.setattr(mbs, '_ping', lambda: None)

    report = mbs.run_status(STATUS)

    assert report['running'] is False
    assert _memory(report) == ('in_effect', 1000, 'default')


def test_status_says_that_the_rule_is_not_in_effect_where_memory_cannot_be_read(config, monkeypatch):
    """The control is the test above: the same call on a machine with a reading."""
    monkeypatch.setattr(mbs, '_ping', lambda: None)
    monkeypatch.setattr(_build_memory, 'read_memory', lambda _path=None: None)

    assert mbs.run_status(STATUS)['memory_rule'] == 'not_in_effect'
