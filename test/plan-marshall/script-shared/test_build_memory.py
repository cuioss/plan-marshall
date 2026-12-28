#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The rule that starts no further build while the machine is short of memory.

Every reading is given to the code under test, and the machine config lives in a home
of the test's own. Amounts are in MiB; the machine of these tests has 3 000 MiB, so the
default reserve is 1 000 MiB.
"""

from __future__ import annotations

import json

import _build_memory
import _machine_config
import pytest
from _build_directory_state import MachineBuild

MIB = 1024 * 1024
NOW = 1_000_000.0
TOTAL = 3_000


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    return tmp_path


def _configure(home, value) -> None:
    (home / 'marshalld').mkdir(exist_ok=True)
    config = {'version': 1, 'build': {'queue': {'memory_reserve_mb': value, 'max_slots': 3}}}
    (home / 'marshalld' / 'machine-config.json').write_text(json.dumps(config), encoding='utf-8')


def _rule(available: int) -> _build_memory.MemoryRule:
    return _build_memory.memory_rule(_build_memory.MemoryReading(available * MIB, TOTAL * MIB))


def _running(name: str, *, age: float | None = 600.0) -> MachineBuild:
    record = {} if age is None else {'acquired_at': NOW - age}
    return MachineBuild(build_id=name, directory=name, running=True, arrival=NOW - 900, record=record)


def _waiting(name: str, arrival: float, *, for_memory: bool = True) -> MachineBuild:
    record = {'waits_for': 'memory'} if for_memory else {}
    return MachineBuild(build_id=name, directory=name, running=False, arrival=arrival, record=record)


def _held(available: int, *builds: MachineBuild, arrival: float = NOW) -> bool:
    return _build_memory.memory_shortage('asking', arrival, builds, NOW, _rule(available)) is not None


# -- the reading ---------------------------------------------------------------


def test_the_reading_is_the_available_and_the_total_memory_of_meminfo(tmp_path):
    meminfo = tmp_path / 'meminfo'
    meminfo.write_text('MemTotal:       16000 kB\nMemFree:  1 kB\nMemAvailable:    4000 kB\n', encoding='utf-8')

    assert _build_memory.read_memory(meminfo) == _build_memory.MemoryReading(4000 * 1024, 16000 * 1024)


@pytest.mark.parametrize(
    'content',
    ['MemTotal: 16000 kB\n', 'MemTotal: many kB\nMemAvailable: 4000 kB\n', 'MemTotal: 0 kB\nMemAvailable: 0 kB\n', ''],
    ids=['no-available', 'not-a-number', 'no-total', 'empty'],
)
def test_a_source_that_does_not_state_both_amounts_is_no_reading(tmp_path, content):
    meminfo = tmp_path / 'meminfo'
    meminfo.write_text(content, encoding='utf-8')

    assert _build_memory.read_memory(meminfo) is None


def test_a_source_that_is_not_there_is_no_reading(tmp_path):
    assert _build_memory.read_memory(tmp_path / 'absent') is None


# -- the rule ------------------------------------------------------------------


@pytest.mark.parametrize(('available', 'held'), [(900, True), (1100, False)], ids=['below', 'control-above'])
def test_a_build_waits_while_the_available_memory_is_not_above_the_reserve(home, available, held):
    assert _held(available, _running('other')) is held


def test_the_last_build_starts_whatever_the_memory_says(home):
    """The control is the same reading beside a running build."""
    assert not _held(1)
    assert _held(1, _running('other'))


@pytest.mark.parametrize(('age', 'held'), [(90.0, True), (150.0, False)], ids=['just-started', 'control-longer-ago'])
def test_a_build_that_started_less_than_two_minutes_ago_adds_one_reserve(home, age, held):
    assert _held(1500, _running('other', age=age)) is held


def test_a_running_build_with_no_recorded_start_adds_no_reserve(home):
    assert not _held(1500, _running('other', age=None))


@pytest.mark.parametrize(('arrival', 'held'), [(NOW - 5, True), (NOW + 5, False)], ids=['earlier', 'control-later'])
def test_no_build_starts_while_an_earlier_one_waits_for_memory(home, arrival, held):
    """Not even with memory to spare: the earlier one starts at its next ask."""
    assert _held(2900, _running('other'), _waiting('ahead', arrival)) is held


def test_an_earlier_build_that_waits_for_something_else_adds_none(home):
    assert not _held(1500, _running('other'), _waiting('ahead', NOW - 5, for_memory=False))


def test_no_later_build_starts_before_one_that_waits_for_memory_when_nothing_runs(home):
    """The earlier one starts at its next ask; the control is the same ask without it."""
    assert _held(900, _waiting('ahead', NOW - 5))
    assert not _held(900)


def test_the_shortage_names_the_available_and_the_required_amount(home):
    shortage = _build_memory.memory_shortage('asking', NOW, [_running('other', age=10.0)], NOW, _rule(1500))

    assert shortage is not None
    assert shortage.as_fields() == {'available_mb': 1500, 'required_mb': 2000}
    assert shortage.describe() == 'available 1500 MiB, required more than 2000 MiB'


def test_the_asking_build_does_not_count_against_itself(home):
    own = MachineBuild(build_id='asking', directory='x', running=True, arrival=NOW, record={'acquired_at': NOW})

    assert not _held(1, own)


# -- the setting ---------------------------------------------------------------


def test_the_reserve_is_a_third_of_the_memory_when_nothing_is_set(home):
    rule = _rule(2500)

    assert (rule.reserve, rule.setting.source, rule.state) == (1000 * MIB, 'default', 'in_effect')


@pytest.mark.parametrize(('available', 'held'), [(1500, True), (2500, False)], ids=['below', 'control-above'])
def test_a_set_reserve_replaces_the_default(home, available, held):
    _configure(home, 2000)

    assert _rule(available).setting.source == 'machine_config'
    assert _held(available, _running('other')) is held


def test_a_reserve_of_zero_turns_the_rule_off(home):
    """The control is the same reading under the default reserve."""
    assert _held(1, _running('other'))
    _configure(home, 0)

    assert not _held(1, _running('other'))
    assert _rule(1).state == 'off'


@pytest.mark.parametrize('value', [-1, True, '2000', 1.5, None], ids=repr)
def test_an_invalid_setting_is_named_and_the_default_applies(home, value):
    _configure(home, value)

    rule = _rule(900)

    assert (rule.setting.source, rule.reserve) == ('invalid', 1000 * MIB)
    assert 'memory_reserve_mb' in (rule.setting.detail or '')
    assert _held(900, _running('other'))


def test_an_unreadable_config_is_named_and_the_default_applies(home):
    (home / 'marshalld').mkdir()
    (home / 'marshalld' / 'machine-config.json').write_text('{not json', encoding='utf-8')

    assert (_rule(900).setting.source, _rule(900).reserve) == ('unreadable', 1000 * MIB)


def test_without_a_reading_nothing_is_held_back_and_the_rule_says_so(home, monkeypatch):
    """The control is the same build with a reading below the reserve."""
    monkeypatch.setattr(_build_memory, 'read_memory', lambda _path=None: None)
    rule = _build_memory.memory_rule()

    assert _build_memory.memory_shortage('asking', NOW, [_running('other')], NOW, rule) is None
    assert rule.report()['memory_rule'] == 'not_in_effect'
    assert _held(1, _running('other'))


def test_the_report_states_the_rule_the_reserve_and_the_reading(home):
    assert _rule(2000).report() == {
        'memory_rule': 'in_effect',
        'memory_reserve_mb': 1000,
        'memory_reserve_source': 'default',
        'memory_available_mb': 2000,
    }


# -- the writer ----------------------------------------------------------------


def test_the_writer_stores_the_reserve_and_keeps_the_other_settings(home):
    _configure(home, 500)

    stored = _machine_config.write_memory_reserve(2000)

    assert (stored.megabytes, stored.source) == (2000, 'machine_config')
    assert _machine_config.resolve_max_slots().value == 3


def test_the_cap_writer_keeps_the_reserve(home):
    _configure(home, 500)

    _machine_config.write_max_slots(4)

    assert _machine_config.resolve_memory_reserve().megabytes == 500


@pytest.mark.parametrize('value', [-1, True, 1.5], ids=repr)
def test_the_writer_refuses_a_value_that_is_no_reserve_and_changes_nothing(home, value):
    _configure(home, 500)
    before = (home / 'marshalld' / 'machine-config.json').read_bytes()

    with pytest.raises(ValueError, match='memory_reserve_mb'):
        _machine_config.write_memory_reserve(value)

    assert (home / 'marshalld' / 'machine-config.json').read_bytes() == before
