#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The build ``--env`` option: quoting, repetition, refusal and build identity.

These tests drive the shared run path through a wrapper's own parser so the
option surface, the value reader and the routing seam are exercised together.
Every refusal case is paired with a matched control that differs in one
variable — the spelling of the value or the presence of the flag — so a guard
that fires on everything cannot pass.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

import _build_execute_factory as factory
import pytest
from _build_server_protocol import describe_command

from conftest import load_script_module, parse_ns

_PYPROJECT = load_script_module(
    'plan-marshall', 'build-pyproject', 'pyproject_build.py', '_env_test_pyproject_build', register=False
)

_SECRET = 'SUPERSECRETVALUE'


def _args(*env_argv: str, execution_mode: str = 'in_process', command_args: str = 'verify'):
    args = parse_ns(
        'plan-marshall',
        'build-pyproject',
        'pyproject_build.py',
        'run',
        '--command-args',
        command_args,
        *env_argv,
        '--plan-id',
        'P',
        register=False,
    )
    args.project_dir = '/tree'
    args.execution_mode = execution_mode
    return args


def _capture_env_vars(monkeypatch, *env_argv: str) -> Any:
    seen: dict = {}

    def _execute(**kwargs):
        seen.update(kwargs)
        return {'status': 'success', 'exit_code': 0, 'duration_seconds': 0, 'log_file': '', 'command': 'c'}

    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: (None, 'no_notation'))
    monkeypatch.setattr(factory, 'execute_direct_base', _execute)
    monkeypatch.setattr(factory, 'cmd_run_common', lambda **kw: 0)

    assert _PYPROJECT.cmd_run(_args(*env_argv)) == 0
    return seen['env_vars']


# =============================================================================
# Reading the value
# =============================================================================


def test_quoted_value_with_spaces_is_kept_whole(monkeypatch):
    """A quoted value with spaces arrives whole, as in a shell."""
    env_vars = _capture_env_vars(monkeypatch, '--env', "MAVEN_OPTS='-Xmx1g -Xss4m' CI=true")

    assert env_vars == {'MAVEN_OPTS': '-Xmx1g -Xss4m', 'CI': 'true'}


def test_simple_value_without_spaces_control(monkeypatch):
    """The matched control: a value with no space parses as before."""
    env_vars = _capture_env_vars(monkeypatch, '--env', 'CI=true')

    assert env_vars == {'CI': 'true'}


def test_repeated_env_flags_all_count_and_later_name_wins(monkeypatch):
    """Every occurrence counts; the later value of the same name wins."""
    env_vars = _capture_env_vars(monkeypatch, '--env', 'A=1', '--env', 'B=2', '--env', 'A=3')

    assert env_vars == {'A': '3', 'B': '2'}


def test_single_env_flag_control(monkeypatch):
    """The matched control: one occurrence still yields its single pair."""
    env_vars = _capture_env_vars(monkeypatch, '--env', 'A=1')

    assert env_vars == {'A': '1'}


# =============================================================================
# Refusing an unreadable value
# =============================================================================


@pytest.mark.parametrize(
    'bad_value',
    [
        pytest.param(f'MAVEN_OPTS=-Xmx1g {_SECRET}', id='word-without-equals'),
        pytest.param(f'={_SECRET}', id='empty-name'),
        pytest.param(f"MAVEN_OPTS='{_SECRET}", id='open-quote'),
    ],
)
@pytest.mark.parametrize('mode', ['auto', 'in_process', 'daemon'])
def test_invalid_env_refuses_before_any_build_in_every_mode(monkeypatch, capsys, bad_value, mode):
    """An unreadable value refuses with ``invalid_env``, shows no value, runs nothing."""
    routed: list = []

    def _route(*a, **k):
        routed.append(True)
        return None, 'disabled'

    executed: list = []

    def _execute(**kwargs):
        executed.append(kwargs)
        return {'status': 'success', 'exit_code': 0, 'duration_seconds': 0, 'log_file': '', 'command': 'c'}

    monkeypatch.setattr(factory, '_route_to_daemon', _route)
    monkeypatch.setattr(factory, 'execute_direct_base', _execute)

    rc = _PYPROJECT.cmd_run(_args('--env', bad_value, execution_mode=mode))

    assert rc == 1
    out = capsys.readouterr().out
    data = parse_output(out)
    assert data['status'] == 'error'
    assert data['error'] == 'invalid_env'
    assert 'NAME=VALUE' in data['message']
    assert 'quote' in data['message'].lower()
    assert _SECRET not in out
    assert routed == []
    assert executed == []


def test_valid_env_control_starts_the_build(monkeypatch):
    """The matched control: the same value without the defect starts the build."""
    executed: list = []

    def _execute(**kwargs):
        executed.append(kwargs)
        return {'status': 'success', 'exit_code': 0, 'duration_seconds': 0, 'log_file': '', 'command': 'c'}

    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: (None, 'no_notation'))
    monkeypatch.setattr(factory, 'execute_direct_base', _execute)
    monkeypatch.setattr(factory, 'cmd_run_common', lambda **kw: 0)

    rc = _PYPROJECT.cmd_run(_args('--env', 'MAVEN_OPTS=-Xmx1g', execution_mode='auto'))

    assert rc == 0
    assert len(executed) == 1
    assert executed[0]['env_vars'] == {'MAVEN_OPTS': '-Xmx1g'}


# =============================================================================
# The build-identity reader uses the same reader and never raises
# =============================================================================


def _env_command(*env_argv: str) -> list[str]:
    return [
        'python3',
        '/tree/.plan/execute-script.py',
        'plan-marshall:build-maven:maven',
        'run',
        '--command-args',
        'verify',
        *env_argv,
    ]


def test_describe_command_reads_quoted_env_with_the_same_reader():
    """Quoted and backslash-escaped spellings of one environment share a variant."""
    quoted = describe_command(_env_command('--env', "A='x y'"))
    escaped = describe_command(_env_command('--env', 'A=x\\ y'))
    different = describe_command(_env_command('--env', 'A=x'))

    assert quoted.variant == escaped.variant
    assert quoted.variant != different.variant


def test_no_quote_env_keeps_the_duration_key():
    """A command whose pairs hold no quote keeps the key its durations used."""
    variant = describe_command(_env_command('--env', 'A=1 B=2')).variant

    canonical = json.dumps(sorted({'A': '1', 'B': '2'}.items()), ensure_ascii=False)
    expected = 'env=sha256:' + hashlib.sha256(canonical.encode('utf-8')).hexdigest()
    assert variant == expected


def test_unquoted_space_value_falls_back_to_the_old_duration_key():
    """An unreadable legacy environment keeps the key the old split produced."""
    variant = describe_command(_env_command('--env', 'MAVEN_OPTS=-Xmx1g -Xss4m')).variant

    canonical = json.dumps(sorted({'MAVEN_OPTS': '-Xmx1g'}.items()), ensure_ascii=False)
    expected = 'env=sha256:' + hashlib.sha256(canonical.encode('utf-8')).hexdigest()
    assert variant == expected


def test_unreadable_env_is_described_without_an_exception():
    """A foreign submitted command with an unreadable environment is still described."""
    description = describe_command(_env_command('--env', "A='unclosed"))

    assert isinstance(description.variant, str)


@pytest.mark.parametrize(
    'blank', ['', '   ', '\f', '\v', '\xa0'], ids=['empty', 'spaces', 'form-feed', 'vertical-tab', 'nbsp']
)
def test_a_whitespace_only_env_counts_as_not_given(monkeypatch, blank):
    """Every whitespace-only occurrence is not given rather than an invalid value."""
    env_vars = _capture_env_vars(monkeypatch, '--env', blank)

    assert env_vars is None


def test_an_empty_env_describes_the_same_build():
    """An option holding no pair counts as not given; a pair beside an empty one counts."""
    bare = describe_command(_env_command())
    paired = describe_command(_env_command('--env', 'A=1'))

    assert describe_command(_env_command('--env', '')) == bare
    assert describe_command(_env_command('--env', '   ')) == bare
    assert describe_command(_env_command('--env', '', '--env', 'A=1')) == paired


def test_describe_command_with_an_invalid_byte_never_raises():
    """A command whose --env value holds a byte that is not UTF-8 is still described."""
    control = describe_command(_env_command('--env', 'TOKEN=ok'))
    description = describe_command(_env_command('--env', 'TOKEN=\udcff'))

    assert control.variant.startswith('env=sha256:')
    assert isinstance(description.variant, str)


def parse_output(text: str) -> dict:
    """Parse the TOON error envelope the refusal emitted."""
    from toon_parser import parse_toon

    return parse_toon(text)
