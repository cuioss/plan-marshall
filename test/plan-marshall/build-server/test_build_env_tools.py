#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Every build tool shares the ``--env`` option and its in-process route.

The option is declared once on the shared run parser, so Maven and Gradle read
it exactly as npm and Python do: in ``auto`` a build carrying it stays in
process with ``env_or_working_dir_set``; in ``daemon`` it is refused with that
reason; a build without it routes as before. The negative cases are paired with
a matched control that differs in one variable.
"""

from __future__ import annotations

import stat
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import _build_execute_factory as factory
import pytest

from conftest import PROJECT_ROOT, load_script_module, parse_ns, run_script

_TOOL_SPECS = [
    (parts[1], f'{parts[2]}.py') for parts in (notation.split(':') for notation in factory.routable_notations())
]
_TOOL_IDS = [skill for skill, _script in _TOOL_SPECS]
assert _TOOL_SPECS and _TOOL_IDS

_TOOL_MODULES = {
    skill: load_script_module('plan-marshall', skill, script, f'_env_test_{skill.replace("-", "_")}', register=False)
    for skill, script in _TOOL_SPECS
}
_TOOL_SCRIPTS = dict(_TOOL_SPECS)


def _args(skill: str, *extra: str, command_args: str = 'verify'):
    args = parse_ns(
        'plan-marshall',
        skill,
        _TOOL_SCRIPTS[skill],
        'run',
        '--command-args',
        command_args,
        *extra,
        '--plan-id',
        'P',
        register=False,
    )
    args.project_dir = '/tree'
    return args


def _capture(monkeypatch, skill: str, *env_argv: str):
    seen: dict = {}

    def _execute(**kwargs):
        seen.update(kwargs)
        return {'status': 'success', 'exit_code': 0, 'duration_seconds': 0, 'log_file': '', 'command': 'c'}

    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: (None, 'no_notation'))
    monkeypatch.setattr(factory, 'execute_direct_base', _execute)
    monkeypatch.setattr(factory, 'cmd_run_common', lambda **kw: 0)

    rc = _TOOL_MODULES[skill].cmd_run(_args(skill, *env_argv))
    assert rc == 0
    return seen


@pytest.mark.parametrize('skill', _TOOL_IDS)
def test_build_env_parser_keeps_quoted_and_repeated_occurrences(monkeypatch, skill):
    """All four tools accept quoted values and every repeated occurrence."""
    seen = _capture(
        monkeypatch,
        skill,
        '--env',
        "MAVEN_OPTS='-Xmx1g -Xss4m' CI=true",
        '--env',
        'A=1',
        '--env',
        'B=2',
        '--env',
        'A=3',
    )

    assert seen['env_vars'] == {'MAVEN_OPTS': '-Xmx1g -Xss4m', 'CI': 'true', 'A': '3', 'B': '2'}


@pytest.mark.parametrize('skill', _TOOL_IDS)
def test_build_env_parser_simple_control(monkeypatch, skill):
    """The matched control: one plain pair still parses for every tool."""
    seen = _capture(monkeypatch, skill, '--env', 'CI=true')

    assert seen['env_vars'] == {'CI': 'true'}


@pytest.mark.parametrize(
    'bad_value',
    [
        pytest.param('MAVEN_OPTS=-Xmx1g SUPERSECRET', id='word-without-equals'),
        pytest.param('=SUPERSECRET', id='empty-name'),
        pytest.param("MAVEN_OPTS='SUPERSECRET", id='open-quote'),
    ],
)
@pytest.mark.parametrize('skill', _TOOL_IDS)
def test_build_env_invalid_is_refused_for_every_tool(monkeypatch, capsys, skill, bad_value):
    """Every build tool refuses an unreadable value with ``invalid_env`` and runs nothing."""
    executed: list = []
    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: (None, 'no_notation'))
    monkeypatch.setattr(factory, 'execute_direct_base', lambda **kw: executed.append(kw))

    rc = _TOOL_MODULES[skill].cmd_run(_args(skill, '--env', bad_value))

    assert rc == 1
    out = capsys.readouterr().out
    assert 'error: invalid_env' in out
    assert 'NAME=VALUE' in out
    assert 'quote' in out.lower()
    assert 'SUPERSECRET' not in out
    assert executed == []


@pytest.mark.parametrize('skill', ['build-maven', 'build-gradle'])
def test_build_env_auto_runs_in_process_and_names_the_reason(monkeypatch, capsys, skill):
    """auto with --env never routes; it runs in process and records the reason."""
    routed: list = []

    def _route(*a, **k):
        routed.append(True)
        return None, 'no_notation'

    seen: dict = {}

    def _execute(**kwargs):
        seen.update(kwargs)
        return {'status': 'success', 'exit_code': 0, 'duration_seconds': 0, 'log_file': '', 'command': 'c'}

    monkeypatch.setattr(factory, '_route_to_daemon', _route)
    monkeypatch.setattr(factory, 'execute_direct_base', _execute)
    monkeypatch.setattr(factory, 'cmd_run_common', lambda **kw: 0)

    rc = _TOOL_MODULES[skill].cmd_run(_args(skill, '--env', 'MAVEN_OPTS=-Xmx1g', '--execution-mode', 'auto'))

    assert rc == 0
    assert routed == []
    assert seen['env_vars'] == {'MAVEN_OPTS': '-Xmx1g'}
    err = capsys.readouterr().err
    assert 'resolved=in_process' in err
    assert 'reason=env_or_working_dir_set' in err


@pytest.mark.parametrize('skill', ['build-maven', 'build-gradle'])
def test_build_env_daemon_is_refused_and_starts_no_build(monkeypatch, capsys, skill):
    """daemon with --env fails loud with the reason and never probes or executes."""
    routed: list = []
    executed: list = []
    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: routed.append(True) or (None, 'disabled'))
    monkeypatch.setattr(factory, 'execute_direct_base', lambda **kw: executed.append(kw))

    rc = _TOOL_MODULES[skill].cmd_run(_args(skill, '--env', 'MAVEN_OPTS=-Xmx1g', '--execution-mode', 'daemon'))

    assert rc == 1
    out = capsys.readouterr().out
    assert 'error: daemon_required' in out
    assert 'reason: env_or_working_dir_set' in out
    assert routed == []
    assert executed == []


@pytest.mark.parametrize('skill', ['build-maven', 'build-gradle'])
def test_build_env_without_env_flag_still_routes(monkeypatch, skill, tmp_path):
    """The matched control: the same invocation without --env is given to the server."""
    canned = {
        'status': 'success',
        'exit_code': 0,
        'duration_seconds': 1,
        'log_file': str(tmp_path / 'log'),
        'command': 'c',
    }
    routed: list = []
    executed: list = []

    def _route(*a, **k):
        routed.append(True)
        return canned, ''

    monkeypatch.setattr(factory, '_route_to_daemon', _route)
    monkeypatch.setattr(factory, 'execute_direct_base', lambda **kw: executed.append(kw))
    monkeypatch.setattr(factory, 'cmd_run_common', lambda **kw: 0)

    rc = _TOOL_MODULES[skill].cmd_run(_args(skill, '--execution-mode', 'auto'))

    assert rc == 0
    assert routed == [True]
    assert executed == []


@pytest.mark.parametrize('skill', _TOOL_IDS)
@pytest.mark.parametrize('empty', ['', '   '], ids=['empty', 'spaces'])
def test_an_env_holding_no_pair_counts_as_not_given(monkeypatch, skill, empty):
    """An empty or whitespace-only option is not given to the build at all."""
    seen = _capture(monkeypatch, skill, '--env', empty)

    assert seen['env_vars'] is None


@pytest.mark.parametrize('skill', _TOOL_IDS)
def test_an_empty_env_beside_a_pair_still_counts(monkeypatch, skill):
    """An option with a pair beside an empty one is still given."""
    seen = _capture(monkeypatch, skill, '--env', '', '--env', 'A=1')

    assert seen['env_vars'] == {'A': '1'}


@pytest.mark.parametrize('skill', _TOOL_IDS)
@pytest.mark.parametrize('mode', ['auto', 'daemon'])
@pytest.mark.parametrize('empty', ['', '   '], ids=['empty', 'spaces'])
def test_a_pairless_env_is_routed_like_no_env(monkeypatch, skill, mode, empty, tmp_path):
    """The server is given a build with an empty or whitespace-only --env."""
    canned = {
        'status': 'success',
        'exit_code': 0,
        'duration_seconds': 1,
        'log_file': str(tmp_path / 'log'),
        'command': 'c',
    }
    routed: list[bool] = []

    def _route(*_a, **_k):
        routed.append(True)
        return canned, ''

    monkeypatch.setattr(factory, '_route_to_daemon', _route)
    monkeypatch.setattr(factory, '_append_gate_build_row', lambda **_kwargs: None)
    monkeypatch.setattr(factory, 'cmd_run_common', lambda **_kwargs: 0)

    rc = _TOOL_MODULES[skill].cmd_run(_args(skill, '--env', empty, '--execution-mode', mode))

    assert (rc, routed) == (0, [True])


@pytest.mark.parametrize('skill', _TOOL_IDS)
@pytest.mark.parametrize(('flags', 'alone'), [(['--no-parallel'], True), ([], False)], ids=['flagged', 'control'])
def test_build_env_no_parallel_reaches_the_lock(monkeypatch, skill, flags, alone):
    """--no-parallel with --env still asks the directory lock to run alone."""
    seen: dict = {}

    @contextmanager
    def _lock(directory, **kwargs):
        seen.update(kwargs)
        yield SimpleNamespace(waited_seconds=0.0, ticket='T')

    monkeypatch.setenv('MARSHALLD_JOB', 'JOB-7')
    monkeypatch.setattr(factory, '_route_to_daemon', lambda *a, **k: (None, 'no_notation'))
    monkeypatch.setattr(factory, 'directory_lock', _lock)
    monkeypatch.setattr(
        factory,
        'execute_direct_base',
        lambda **kw: {'status': 'success', 'exit_code': 0, 'duration_seconds': 0, 'log_file': '', 'command': 'c'},
    )
    monkeypatch.setattr(factory, 'cmd_run_common', lambda **kw: 0)

    rc = _TOOL_MODULES[skill].cmd_run(_args(skill, '--env', 'A=1', *flags))

    assert rc == 0
    assert seen['no_parallel'] is alone


def _write_wrapper(tmp_path, name: str, body: str) -> None:
    path = tmp_path / name
    path.write_text(body, encoding='utf-8')
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


@pytest.mark.parametrize(
    ('notation', 'wrapper', 'env_name'),
    [
        ('plan-marshall:build-maven:maven', 'mvnw', 'MAVEN_OPTS'),
        ('plan-marshall:build-gradle:gradle', 'gradlew', 'GRADLE_OPTS'),
    ],
    ids=['maven', 'gradle'],
)
def test_build_env_value_with_spaces_reaches_the_started_process(tmp_path, notation, wrapper, env_name):
    """auto with a quoted value runs in process through the executor and reaches the child whole."""
    if wrapper == 'mvnw':
        body = (
            '#!/bin/bash\n'
            'LOG_FILE=""\n'
            'while [[ $# -gt 0 ]]; do\n'
            '  case "$1" in -l) LOG_FILE="$2"; shift 2 ;; *) shift ;; esac\n'
            'done\n'
            'echo "SEEN_OPT=${MAVEN_OPTS}" > "$LOG_FILE"\n'
            'echo "[INFO] BUILD SUCCESS" >> "$LOG_FILE"\n'
            'exit 0\n'
        )
    else:
        body = '#!/bin/bash\necho "SEEN_OPT=${GRADLE_OPTS}"\necho "[INFO] BUILD SUCCESS"\nexit 0\n'
    _write_wrapper(tmp_path, wrapper, body)
    (tmp_path / '.plan' / 'local').mkdir(parents=True)
    executor = PROJECT_ROOT / '.plan' / 'execute-script.py'

    result = run_script(
        executor,
        notation,
        'run',
        '--command-args',
        'verify',
        '--env',
        f"{env_name}='-Xmx1g -Xss4m'",
        '--project-dir',
        str(tmp_path),
        cwd=tmp_path,
        env_overrides={'PLAN_BASE_DIR': str(tmp_path / '.plan'), 'HOME': str(tmp_path)},
        timeout=60,
    )

    assert result.returncode == 0, result.stderr
    data = result.toon()
    assert data['status'] == 'success', (data, result.stderr)
    log_path = Path(data['log_file'])
    if not log_path.is_absolute():
        log_path = tmp_path / log_path
    log_text = log_path.read_text(encoding='utf-8')
    assert 'SEEN_OPT=-Xmx1g -Xss4m' in log_text
    assert 'resolved=in_process' in result.stderr
    assert 'reason=env_or_working_dir_set' in result.stderr


@pytest.mark.parametrize(
    ('notation', 'wrapper', 'env_name'),
    [
        ('plan-marshall:build-maven:maven', 'mvnw', 'MAVEN_OPTS'),
        ('plan-marshall:build-gradle:gradle', 'gradlew', 'GRADLE_OPTS'),
    ],
    ids=['maven', 'gradle'],
)
def test_build_env_daemon_refuses_before_the_started_process(tmp_path, notation, wrapper, env_name):
    """daemon with --env starts nothing: the wrapper's marker file never appears."""
    marker = tmp_path / 'started'
    _write_wrapper(tmp_path, wrapper, f'#!/bin/bash\ntouch "{marker}"\nexit 0\n')
    (tmp_path / '.plan' / 'local').mkdir(parents=True)
    executor = PROJECT_ROOT / '.plan' / 'execute-script.py'

    result = run_script(
        executor,
        notation,
        'run',
        '--command-args',
        'verify',
        '--env',
        f'{env_name}=-Xmx1g',
        '--execution-mode',
        'daemon',
        '--project-dir',
        str(tmp_path),
        cwd=tmp_path,
        env_overrides={'PLAN_BASE_DIR': str(tmp_path / '.plan'), 'HOME': str(tmp_path)},
        timeout=60,
    )

    data = result.toon()
    assert (result.returncode, data['error'], data['reason']) == (1, 'daemon_required', 'env_or_working_dir_set')
    assert not marker.exists()


@pytest.mark.parametrize(
    'notation',
    ['plan-marshall:build-maven:maven', 'plan-marshall:build-gradle:gradle'],
    ids=['maven', 'gradle'],
)
def test_build_env_reaches_the_script_through_the_executor(tmp_path, notation):
    """The executor accepts --env for Maven and Gradle and relays invalid_env."""
    (tmp_path / '.plan' / 'local').mkdir(parents=True)
    executor = PROJECT_ROOT / '.plan' / 'execute-script.py'

    result = run_script(
        executor,
        notation,
        'run',
        '--command-args',
        'verify',
        '--env',
        '=SECRET',
        '--project-dir',
        str(tmp_path),
        cwd=tmp_path,
        env_overrides={'PLAN_BASE_DIR': str(tmp_path / '.plan'), 'HOME': str(tmp_path)},
        timeout=60,
    )

    data = result.toon()
    assert (result.returncode, data['error']) == (1, 'invalid_env')
    assert 'SECRET' not in result.stdout
