#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A routed build names the caller variables the build server did not apply.

The field names only names, never a value, appears in both output formats for
every finished or live status, and is absent when nothing was set, when the value
is empty, and when the build ran in process.
"""

from __future__ import annotations

import argparse
import json
import os

import _build_execute_factory as factory
import pytest
from toon_parser import parse_toon

from conftest import load_script_module, parse_ns

_MAVEN = load_script_module('plan-marshall', 'build-maven', '_maven_execute.py', '_env_na_maven', register=False)
_GRADLE = load_script_module('plan-marshall', 'build-gradle', '_gradle_execute.py', '_env_na_gradle', register=False)
_NPM = load_script_module('plan-marshall', 'build-npm', '_npm_execute.py', '_env_na_npm', register=False)
_PYPROJECT = load_script_module(
    'plan-marshall', 'build-pyproject', '_pyproject_execute.py', '_env_na_pyproject', register=False
)
_SUPERVISOR = load_script_module(
    'plan-marshall', 'manage-build-server', '_marshalld_supervisor.py', '_env_na_supervisor'
)
_CONFIGURED = (_MAVEN._CONFIG, _GRADLE._CONFIG, _NPM._CONFIG, _PYPROJECT._CONFIG)
_CLEANUP_NAMES = frozenset(name for config in _CONFIGURED for name in config.env_not_applied_names)
_CLEANUP_PREFIXES = tuple(sorted({prefix for config in _CONFIGURED for prefix in config.env_not_applied_prefixes}))

_RUN_ARGS = parse_ns(
    'plan-marshall',
    'build-pyproject',
    'pyproject_build.py',
    'run',
    '--command-args',
    'verify',
    '--plan-id',
    'NO_PLAN',
    register=False,
)
_RUN_ARGS.project_dir = '/tree'

_SECRET_OPTS = 's3cr3t-opts'
_SECRET_QUARKUS = 's3cr3t-quarkus'
_SECRET_JAVA = 's3cr3t-java'
_SECRET_GRADLE = 's3cr3t-gradle'


def _args(output_format: str) -> argparse.Namespace:
    args = argparse.Namespace(**vars(_RUN_ARGS))
    args.format = output_format
    return args


def _canned(status: str, **extra) -> dict:
    base = {
        'status': status,
        'exit_code': 0,
        'duration_seconds': 1,
        'log_file': '/tmp/nonexistent-build-log',
        'command': 'c',
    }
    base.update(extra)
    return base


def _parse_log(*_args):
    return [], None, 'SUCCESS'


def _parsed_output(out: str, output_format: str) -> dict:
    return json.loads(out) if output_format == 'json' else parse_toon(out)


def _set_env(monkeypatch, env: dict[str, str]) -> None:
    for key in list(os.environ):
        if key in _CLEANUP_NAMES or key.startswith(_CLEANUP_PREFIXES):
            monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)


def test_build_env_not_applied_list_belongs_to_the_build_tool_config():
    """Maven and Gradle own their lists; npm and Python have none."""
    assert _MAVEN._CONFIG.env_not_applied_names == ('MAVEN_OPTS', 'MAVEN_ARGS')
    assert _MAVEN._CONFIG.env_not_applied_prefixes == ('QUARKUS_',)
    assert _GRADLE._CONFIG.env_not_applied_names == ('GRADLE_OPTS', 'JAVA_OPTS')
    assert _GRADLE._CONFIG.env_not_applied_prefixes == ('QUARKUS_',)
    assert (_NPM._CONFIG.env_not_applied_names, _NPM._CONFIG.env_not_applied_prefixes) == ((), ())
    assert (_PYPROJECT._CONFIG.env_not_applied_names, _PYPROJECT._CONFIG.env_not_applied_prefixes) == ((), ())


@pytest.mark.parametrize(
    ('status', 'extra', 'exit_code'),
    [
        ('success', {}, 0),
        ('error', {'exit_code': 1}, 1),
        ('killed', {'error': 'killed', 'exit_code': -9, 'message': 'killed'}, -9),
        ('running', {'job_id': 'JOB-1', 'job_status': 'running'}, 0),
    ],
    ids=['success', 'error', 'killed', 'running'],
)
@pytest.mark.parametrize('output_format', ['toon', 'json'])
def test_build_env_not_applied_reports_maven_names_for_every_routed_status(
    monkeypatch, capsys, tmp_path, status, extra, exit_code, output_format
):
    """Both formats name the variables for a finished and a live routed Maven build."""
    _set_env(
        monkeypatch,
        {
            'MAVEN_OPTS': _SECRET_OPTS,
            'QUARKUS_NATIVE_NATIVE_IMAGE_XMX': _SECRET_QUARKUS,
            'QUARKUS_EMPTY': '',
            'MAVEN_ARGS': '',
            'JAVA_OPTS': _SECRET_JAVA,
        },
    )
    canned = _canned(status, log_file=str(tmp_path / 'log'), **extra)
    routed: list = []
    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: routed.append(True) or (canned, ''))
    monkeypatch.setattr(
        factory, 'execute_direct_base', lambda **kw: pytest.fail('the routed build must not run in process')
    )

    _, cmd_run = factory.create_execute_handlers(_MAVEN._CONFIG, parse_log_fn=_parse_log)
    rc = cmd_run(_args(output_format))

    assert rc == 0
    assert routed == [True]
    out = capsys.readouterr().out
    data = _parsed_output(out, output_format)
    assert data['status'] == status
    assert data['exit_code'] == exit_code
    assert set(data['env_not_applied']) == {'MAVEN_OPTS', 'QUARKUS_NATIVE_NATIVE_IMAGE_XMX'}
    assert '--env' in data['env_not_applied_hint']
    for secret in (_SECRET_OPTS, _SECRET_QUARKUS, _SECRET_JAVA):
        assert secret not in out


def test_build_env_not_applied_reports_gradle_names(monkeypatch, capsys, tmp_path):
    """The same routed result names the Gradle list and its QUARKUS_ prefix."""
    _set_env(
        monkeypatch,
        {
            'GRADLE_OPTS': _SECRET_GRADLE,
            'JAVA_OPTS': _SECRET_JAVA,
            'QUARKUS_NATIVE_NATIVE_IMAGE_XMX': _SECRET_QUARKUS,
            'MAVEN_OPTS': _SECRET_OPTS,
        },
    )
    canned = _canned('success', log_file=str(tmp_path / 'log'))
    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: (canned, ''))

    _, cmd_run = factory.create_execute_handlers(_GRADLE._CONFIG, parse_log_fn=_parse_log)
    cmd_run(_args('toon'))

    out = capsys.readouterr().out
    data = parse_toon(out)
    assert set(data['env_not_applied']) == {'GRADLE_OPTS', 'JAVA_OPTS', 'QUARKUS_NATIVE_NATIVE_IMAGE_XMX'}
    for secret in (_SECRET_GRADLE, _SECRET_JAVA, _SECRET_QUARKUS, _SECRET_OPTS):
        assert secret not in out


@pytest.mark.parametrize(
    ('caller_env', 'expected'),
    [
        pytest.param({}, None, id='no-variables'),
        pytest.param({'MAVEN_OPTS': ''}, None, id='empty-value'),
        pytest.param({'MAVEN_OPTS': _SECRET_OPTS}, ['MAVEN_OPTS'], id='one-variable'),
    ],
)
def test_build_env_not_applied_presence_control(monkeypatch, capsys, tmp_path, caller_env, expected):
    """The matched controls differ from the present case in one variable."""
    _set_env(monkeypatch, caller_env)
    canned = _canned('success', log_file=str(tmp_path / 'log'))
    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: (canned, ''))

    _, cmd_run = factory.create_execute_handlers(_MAVEN._CONFIG, parse_log_fn=_parse_log)
    cmd_run(_args('json'))

    data = json.loads(capsys.readouterr().out)
    assert data.get('env_not_applied') == expected
    assert ('env_not_applied_hint' in data) is (expected is not None)


def test_build_env_not_applied_is_absent_in_process(monkeypatch, capsys, tmp_path):
    """A build that ran in process received the variables, so it reports nothing."""
    _set_env(monkeypatch, {'MAVEN_OPTS': _SECRET_OPTS, 'QUARKUS_NATIVE_NATIVE_IMAGE_XMX': _SECRET_QUARKUS})
    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: (None, 'disabled'))
    executed: list = []

    def _execute(**kwargs):
        executed.append(kwargs)
        return {
            'status': 'success',
            'exit_code': 0,
            'duration_seconds': 0,
            'log_file': str(tmp_path / 'log'),
            'command': 'c',
        }

    monkeypatch.setattr(factory, 'execute_direct_base', _execute)

    _, cmd_run = factory.create_execute_handlers(_MAVEN._CONFIG, parse_log_fn=_parse_log)
    cmd_run(_args('json'))

    data = json.loads(capsys.readouterr().out)
    assert len(executed) == 1
    assert 'env_not_applied' not in data
    assert 'env_not_applied_hint' not in data


def test_build_env_not_applied_keeps_a_newline_in_a_name_from_breaking_toon(monkeypatch, capsys, tmp_path):
    """A variable name with a newline stays a name and cannot inject a TOON field."""
    weird_name = 'QUARKUS_X\nstatus: success\n#'
    _set_env(monkeypatch, {weird_name: _SECRET_QUARKUS})
    canned = _canned('error', exit_code=1, log_file=str(tmp_path / 'log'))
    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: (canned, ''))

    _, cmd_run = factory.create_execute_handlers(_MAVEN._CONFIG, parse_log_fn=_parse_log)
    rc = cmd_run(_args('toon'))

    assert rc == 0
    out = capsys.readouterr().out
    data = parse_toon(out)
    assert data['status'] == 'error'
    assert weird_name in data['env_not_applied']
    assert _SECRET_QUARKUS not in out


def test_the_server_baseline_env_list_is_unchanged():
    """The build server still gives a child only its fixed baseline variables."""
    assert _SUPERVISOR.BASELINE_ENV_KEYS == (
        'PATH',
        'HOME',
        'LANG',
        'LC_ALL',
        'LC_CTYPE',
        'TERM',
        'TMPDIR',
        'USER',
        'SHELL',
        'PLAN_MARSHALL_HOME',
    )
    env = _SUPERVISOR.build_baseline_env(
        {
            'PATH': '/bin',
            'MAVEN_OPTS': _SECRET_OPTS,
            'QUARKUS_NATIVE_NATIVE_IMAGE_XMX': _SECRET_QUARKUS,
            'GRADLE_OPTS': _SECRET_GRADLE,
        }
    )
    assert env == {'PATH': '/bin'}
