#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The executor keeps ``--env`` values out of the change ledger and the script log."""

from __future__ import annotations

import json
import stat
from pathlib import Path
from typing import Any

import pytest
from _executor_template_render import format_script_mappings, render_executor_template

from conftest import MARKETPLACE_ROOT, run_script

_BUILD_NOTATION = 'plan-marshall:build-pyproject:pyproject_build'
_MAVEN_NOTATION = 'plan-marshall:build-maven:maven'
_PYPROJECT_WRAPPER = MARKETPLACE_ROOT / 'plan-marshall/skills/build-pyproject/scripts/pyproject_build.py'


def _executor(tmp_path: Path, mappings: dict[str, Path]) -> Path:
    path = tmp_path / '.plan' / 'execute-script.py'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_executor_template(format_script_mappings(mappings)), encoding='utf-8')
    return path


def _run(tmp_path: Path, executor: Path, *args: str) -> Any:
    return run_script(
        executor,
        *args,
        cwd=tmp_path,
        env_overrides={'PLAN_BASE_DIR': str(tmp_path / '.plan'), 'HOME': str(tmp_path)},
        timeout=60,
    )


def _ledger(tmp_path: Path) -> list[dict[str, Any]]:
    path = tmp_path / '.plan' / 'work' / 'change-ledger.jsonl'
    assert path.is_file(), f'no change ledger at {path}'
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def _script_log(tmp_path: Path) -> str:
    logs = sorted((tmp_path / '.plan' / 'logs').glob('script-execution-*.log'))
    return ''.join(path.read_text(encoding='utf-8') for path in logs)


def _write_executable(path: Path, body: str) -> None:
    path.write_text(body, encoding='utf-8')
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def test_a_successful_build_sees_the_env_and_the_ledger_keeps_only_the_names(tmp_path: Path) -> None:
    """The child process gets the value; the ledger and log keep only ``NAME=***``."""
    _write_executable(
        tmp_path / 'mvnw',
        '#!/bin/bash\n'
        'LOG_FILE=""\n'
        'while [[ $# -gt 0 ]]; do\n'
        '  case "$1" in -l) LOG_FILE="$2"; shift 2 ;; *) shift ;; esac\n'
        'done\n'
        'echo "SEEN_TOKEN=${TOKEN} SEEN_CI=${CI}" > "$LOG_FILE"\n'
        'echo "[INFO] BUILD SUCCESS" >> "$LOG_FILE"\n'
        'exit 0\n',
    )
    (tmp_path / '.plan' / 'local').mkdir(parents=True, exist_ok=True)
    executor = _executor(
        tmp_path, {_MAVEN_NOTATION: MARKETPLACE_ROOT / 'plan-marshall/skills/build-maven/scripts/maven.py'}
    )

    result = _run(
        tmp_path,
        executor,
        _MAVEN_NOTATION,
        'run',
        '--command-args',
        'verify',
        '--env',
        'TOKEN=S3CR3T CI=true',
        '--project-dir',
        str(tmp_path),
    )

    assert result.returncode == 0, result.stderr
    data = result.toon()
    assert data['status'] == 'success', (data, result.stderr)
    log_path = Path(data['log_file'])
    if not log_path.is_absolute():
        log_path = tmp_path / log_path
    assert 'SEEN_TOKEN=S3CR3T SEEN_CI=true' in log_path.read_text(encoding='utf-8')
    entries = _ledger(tmp_path)
    assert entries[-1]['args'] == (f'run --command-args verify --env TOKEN=*** CI=*** --project-dir {tmp_path}')
    assert entries[-1]['command_args'] == 'verify'
    ledger_text = (tmp_path / '.plan' / 'work' / 'change-ledger.jsonl').read_text(encoding='utf-8')
    assert 'S3CR3T' not in ledger_text
    assert 'S3CR3T' not in _script_log(tmp_path)


@pytest.mark.parametrize(
    ('env_argv', 'masked'),
    [
        (('--env', 'TOKEN=S3CR3T CI=true'), '--env TOKEN=*** CI=***'),
        (('--env=TOKEN=S3CR3T',), '--env=TOKEN=***'),
        (('--env', 'TOKEN=S3CR3T', '--env', 'OTHER=SECRET'), '--env TOKEN=*** --env OTHER=***'),
        (('--env', 'TOKEN=S3CR3T not-a-pair'), '--env ***'),
    ],
    ids=['space-separated-pairs', 'equals-joined', 'two-occurrences', 'unreadable-value'],
)
def test_a_failed_build_masks_every_env_value_in_ledger_and_log(
    tmp_path: Path, env_argv: tuple[str, ...], masked: str
) -> None:
    """A non-zero build script leaves the arguments in both records, masked."""
    seen = tmp_path / 'argv.json'
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        '#!/usr/bin/env python3\n'
        'import json, sys\n'
        f'open({str(seen)!r}, "w", encoding="utf-8").write(json.dumps(sys.argv[1:]))\n'
        'print("status: error")\n'
        'sys.exit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(tmp_path, executor, _BUILD_NOTATION, 'run', '--command-args', 'verify', *env_argv)

    assert result.returncode == 1
    entries = _ledger(tmp_path)
    assert masked in entries[-1]['args']
    assert 'S3CR3T' not in entries[-1]['args']
    log = _script_log(tmp_path)
    assert masked in log
    assert 'S3CR3T' not in log
    # The build itself still received the unchanged value.
    written = json.loads(seen.read_text(encoding='utf-8'))
    assert any('S3CR3T' in token for token in written)


@pytest.mark.parametrize(
    ('extra', 'expected_error', 'masked'),
    [
        (('--env', '=S3CR3T'), 'invalid_env', '--env ***'),
        (('--env', 'TOKEN=S3CR3T', '--execution-mode', 'daemon'), 'daemon_required', '--env TOKEN=***'),
    ],
    ids=['invalid-env', 'daemon-refused'],
)
def test_a_wrapper_refusal_masks_the_env_value_in_ledger_and_log(
    tmp_path: Path, extra: tuple[str, ...], expected_error: str, masked: str
) -> None:
    """A call refused before any build still writes both records without the value."""
    executor = _executor(tmp_path, {_BUILD_NOTATION: _PYPROJECT_WRAPPER})

    result = _run(
        tmp_path, executor, _BUILD_NOTATION, 'run', '--command-args', 'verify', *extra, '--project-dir', str(tmp_path)
    )

    assert result.returncode == 1
    data = result.toon()
    assert data.get('error') == expected_error, (data, result.stderr)
    entries = _ledger(tmp_path)
    assert masked in entries[-1]['args']
    assert 'S3CR3T' not in entries[-1]['args']
    log = _script_log(tmp_path)
    assert masked in log
    assert 'S3CR3T' not in log
    assert 'S3CR3T' not in result.stdout


def test_an_unknown_script_name_masks_the_env_value_in_the_script_log(tmp_path: Path) -> None:
    """An invalid notation logs its arguments too, masked."""
    executor = _executor(tmp_path, {})

    result = _run(
        tmp_path,
        executor,
        'plan-marshall:no-such-skill:no-such-script',
        'run',
        '--command-args',
        'verify',
        '--env',
        'TOKEN=S3CR3T CI=true',
    )

    assert result.returncode == 1
    log = _script_log(tmp_path)
    assert '--env TOKEN=*** CI=***' in log
    assert 'S3CR3T' not in log


def test_an_unknown_script_name_in_a_build_class_records_no_ledger_row_and_the_masked_log(tmp_path: Path) -> None:
    """A build-class notation naming no script is refused without a build row, and logs masked."""
    executor = _executor(tmp_path, {})

    result = _run(
        tmp_path,
        executor,
        'plan-marshall:build-pyproject:pyproject-build',
        'run',
        '--command-args',
        'quality-gate',
        '--env',
        'TOKEN=S3CR3T CI=true',
    )

    assert result.returncode == 1
    assert result.stderr.startswith('SCRIPT_ERROR\tplan-marshall:build-pyproject:pyproject-build\t1\tUnknown notation')
    assert not (tmp_path / '.plan' / 'work' / 'change-ledger.jsonl').exists()
    log = _script_log(tmp_path)
    assert log.count('[ERROR]') == 1
    assert 'run --command-args quality-gate' in log
    assert '--env TOKEN=*** CI=***' in log
    assert 'S3CR3T' not in log


@pytest.mark.parametrize(
    'env_argv',
    [
        ('--timeout', '--env', 'TOKEN=S3CR3T'),
        ('--env', '--env', 'TOKEN=S3CR3T'),
        ('--env', '--timeout', 'TOKEN=S3CR3T'),
    ],
    ids=['option-before-env', 'repeated-env', 'option-after-env'],
)
def test_malformed_env_shapes_still_mask_the_following_pair(tmp_path: Path, env_argv: tuple[str, ...]) -> None:
    """A malformed --env occurrence still hides a following bare NAME=VALUE token."""
    stub = tmp_path / 'stub_build.py'
    stub.write_text('#!/usr/bin/env python3\nprint("status: error")\nraise SystemExit(1)\n', encoding='utf-8')
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(tmp_path, executor, _BUILD_NOTATION, 'run', '--command-args', 'verify', *env_argv)

    assert result.returncode == 1
    row = _ledger(tmp_path)[-1]
    assert 'S3CR3T' not in row['args']
    assert 'S3CR3T' not in _script_log(tmp_path)


def test_a_secret_in_the_subcommand_and_stderr_is_masked(tmp_path: Path) -> None:
    """The log header and captured stderr keep no --env value."""
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        '#!/usr/bin/env python3\nimport sys\nprint("failed TOKEN=S3CR3T", file=sys.stderr)\nraise SystemExit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(tmp_path, executor, _BUILD_NOTATION, '--env=TOKEN=S3CR3T')

    assert result.returncode == 1
    log = _script_log(tmp_path)
    assert 'S3CR3T' not in log
    assert '--env=TOKEN=***' in log


def test_command_args_containing_the_env_text_is_recorded_as_it_is(tmp_path: Path) -> None:
    """Only the executor's own option is masked; a build flag inside --command-args stays."""
    stub = tmp_path / 'stub_build.py'
    stub.write_text('#!/usr/bin/env python3\nprint("status: success")\n', encoding='utf-8')
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    bare = _run(tmp_path, executor, _BUILD_NOTATION, 'run', '--command-args', 'verify', '--project-dir', str(tmp_path))
    assert bare.returncode == 0, bare.stderr
    bare_args = _ledger(tmp_path)[-1]['args']

    carried = _run(
        tmp_path,
        executor,
        _BUILD_NOTATION,
        'run',
        '--command-args',
        'verify --env A=1',
        '--project-dir',
        str(tmp_path),
    )
    assert carried.returncode == 0, carried.stderr
    row = _ledger(tmp_path)[-1]

    assert bare_args == f'run --command-args verify --project-dir {tmp_path}'
    assert row['args'] == f'run --command-args verify --env A=1 --project-dir {tmp_path}'
    assert row['command_args'] == 'verify --env A=1'
