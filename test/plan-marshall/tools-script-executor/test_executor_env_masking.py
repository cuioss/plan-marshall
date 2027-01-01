#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The executor keeps ``--env`` values out of the change ledger and the script log."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from _executor_template_render import format_script_mappings, render_executor_template
from test_execute_script import load_executor_module

from conftest import _MARKETPLACE_SCRIPT_DIRS, MARKETPLACE_ROOT, parse_ns, run_script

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


def test_an_unknown_script_name_outside_a_build_class_writes_no_ledger_row(tmp_path: Path) -> None:
    """The control: a non-build unknown notation was already rowless and logs masked."""
    executor = _executor(tmp_path, {})

    result = _run(
        tmp_path,
        executor,
        'plan-marshall:no-such-skill:no-such-script',
        'run',
        '--command-args',
        'verify',
        '--env',
        'TOKEN=S3CR3T',
    )

    assert result.returncode == 1
    assert not (tmp_path / '.plan' / 'work' / 'change-ledger.jsonl').exists()
    log = _script_log(tmp_path)
    assert '--env TOKEN=***' in log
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


def _init_plan(tmp_path: Path, plan_id: str) -> Path:
    plan_dir = tmp_path / '.plan' / 'plans' / plan_id
    plan_dir.mkdir(parents=True, exist_ok=True)
    (plan_dir / 'status.json').write_text('{}', encoding='utf-8')
    return plan_dir


def test_the_script_error_output_reaches_the_caller_byte_for_byte_and_keeps_the_log_digits(tmp_path: Path) -> None:
    """Only the records get the word-bounded mask; the caller sees the script's exact words."""
    message = 'line 1 of 10, exit 1; a.py:11'
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        f'#!/usr/bin/env python3\nimport sys\nsys.stderr.write({message!r})\nraise SystemExit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(tmp_path, executor, _BUILD_NOTATION, 'run', '--command-args', 'verify', '--env', 'CI=1')

    assert result.returncode == 1
    assert result.stderr == message
    log = _script_log(tmp_path)
    assert 'line *** of 10, exit ***; a.py:11' in log
    assert 'a.py:11' in log


def test_the_ledger_outcome_masks_env_values(tmp_path: Path) -> None:
    """A wrapper payload recorded as outcome carries no environment secret."""
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        '#!/usr/bin/env python3\nprint("status: error\\nmessage: failed TOKEN=S3CR3T")\nraise SystemExit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(tmp_path, executor, _BUILD_NOTATION, 'run', '--command-args', 'verify', '--env', 'TOKEN=S3CR3T')

    assert result.returncode == 1
    ledger_text = (tmp_path / '.plan' / 'work' / 'change-ledger.jsonl').read_text(encoding='utf-8')
    assert 'S3CR3T' not in ledger_text
    assert _ledger(tmp_path)[-1]['outcome']['message'] == 'failed TOKEN=***'


def test_the_ledger_outcome_keeps_typed_gate_fields_while_masking_text(tmp_path: Path) -> None:
    """Masking the outcome leaves typed enum/numeric fields intact for the gate."""
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        '#!/usr/bin/env python3\n'
        'print("status: error\\ntests_population: measured\\ntests_run: 0\\nmessage: failed MODE=measured")\n'
        'raise SystemExit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(tmp_path, executor, _BUILD_NOTATION, 'run', '--command-args', 'verify', '--env', 'MODE=measured')

    assert result.returncode == 1
    outcome = _ledger(tmp_path)[-1]['outcome']
    assert outcome['tests_population'] == 'measured'
    assert outcome['tests_run'] == 0
    assert outcome['message'] == 'failed MODE=***'


def test_the_script_error_output_reaches_the_caller_as_exact_bytes(tmp_path: Path) -> None:
    """The caller gets the child's original stderr bytes, including CR/LF and CR."""
    payload = b'first\r\nsecond\rthird\n'
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        '#!/usr/bin/env python3\n'
        'import sys\n'
        'sys.stderr.buffer.write(b"first\\r\\nsecond\\rthird\\n")\n'
        'raise SystemExit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})
    env = os.environ.copy()
    env.update({'PLAN_BASE_DIR': str(tmp_path / '.plan'), 'HOME': str(tmp_path)})

    pythonpath = os.pathsep.join(_MARKETPLACE_SCRIPT_DIRS)
    if env.get('PYTHONPATH'):
        pythonpath += os.pathsep + env['PYTHONPATH']
    env['PYTHONPATH'] = pythonpath

    result = subprocess.run(
        [sys.executable, str(executor), _BUILD_NOTATION, 'run', '--command-args', 'verify'],
        cwd=tmp_path,
        capture_output=True,
        env=env,
        timeout=60,
    )

    assert result.returncode == 1
    assert result.stderr == payload


def test_the_script_error_output_control_without_env_keeps_the_same_text(tmp_path: Path) -> None:
    """The control differs in the one variable: no --env option supplies a secret to mask."""
    message = 'line 1 of 10, exit 1; a.py:11'
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        f'#!/usr/bin/env python3\nimport sys\nsys.stderr.write({message!r})\nraise SystemExit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(tmp_path, executor, _BUILD_NOTATION, 'run', '--command-args', 'verify')

    assert result.returncode == 1
    assert result.stderr == message
    assert message in _script_log(tmp_path)


@pytest.mark.parametrize(
    ('message', 'masked'),
    [('failed TOKEN=S3CR3T', 'failed TOKEN=***'), ('S3CR3T', '***')],
    ids=['value-behind-its-name', 'value-alone'],
)
def test_a_secret_in_the_script_error_output_reaches_the_caller_and_is_masked_in_both_logs(
    tmp_path: Path, message: str, masked: str
) -> None:
    """The caller keeps the bytes; the script log and the plan work log carry no secret."""
    plan_id = 'env-mask-log'
    plan_dir = _init_plan(tmp_path, plan_id)
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        f'#!/usr/bin/env python3\nimport sys\nsys.stderr.write({message!r})\nraise SystemExit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(
        tmp_path,
        executor,
        _BUILD_NOTATION,
        'run',
        '--command-args',
        'verify',
        '--env',
        'TOKEN=S3CR3T',
        '--plan-id',
        plan_id,
    )

    assert result.returncode == 1
    assert result.stderr == message
    script_log = (plan_dir / 'logs' / 'script-execution.log').read_text(encoding='utf-8')
    work_log = (plan_dir / 'logs' / 'work.log').read_text(encoding='utf-8')
    assert masked in script_log
    assert masked in work_log
    assert 'S3CR3T' not in script_log
    assert 'S3CR3T' not in work_log


def test_a_script_error_output_that_does_not_hold_the_secret_is_unchanged(tmp_path: Path) -> None:
    """The control differs in the one variable: the output carries no --env secret value."""
    plan_id = 'env-mask-unrelated'
    plan_dir = _init_plan(tmp_path, plan_id)
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        '#!/usr/bin/env python3\nimport sys\nsys.stderr.write("unrelated message")\nraise SystemExit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(
        tmp_path,
        executor,
        _BUILD_NOTATION,
        'run',
        '--command-args',
        'verify',
        '--env',
        'TOKEN=S3CR3T',
        '--plan-id',
        plan_id,
    )

    assert result.returncode == 1
    assert result.stderr == 'unrelated message'
    assert 'unrelated message' in (plan_dir / 'logs' / 'script-execution.log').read_text(encoding='utf-8')
    assert 'unrelated message' in (plan_dir / 'logs' / 'work.log').read_text(encoding='utf-8')


def test_the_work_log_selects_the_structured_diagnostic_before_masking(tmp_path: Path) -> None:
    """Masking a status word in stdout must not hide the structured message field."""
    plan_id = 'env-mask-diagnostic'
    plan_dir = _init_plan(tmp_path, plan_id)
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        '#!/usr/bin/env python3\nprint("status: error\\nmessage: boom")\nraise SystemExit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(
        tmp_path,
        executor,
        _BUILD_NOTATION,
        'run',
        '--command-args',
        'verify',
        '--env',
        'MODE=error',
        '--plan-id',
        plan_id,
    )

    assert result.returncode == 1
    work_log = (plan_dir / 'logs' / 'work.log').read_text(encoding='utf-8')
    assert 'detail=boom' in work_log
    assert 'detail=status' not in work_log


def test_the_work_log_masks_the_selected_detail_before_truncating(monkeypatch) -> None:
    """A secret crossing the truncation boundary is masked in full, not cut to a prefix."""
    executor = load_executor_module()
    calls: list[tuple] = []
    monkeypatch.setattr(executor, 'log_entry', lambda *args: calls.append(args))
    stdout = 'a' * 490 + 'TOKEN=S3CR3T ' + 'z' * 20

    executor.emit_dispatch_failure_work_log(
        notation='plan-marshall:manage-files:manage-files',
        exit_code=1,
        stdout=stdout,
        stderr='',
        script_args=['read', '--plan-id', 'p', '--env', 'TOKEN=S3CR3T'],
        audit_plan_id=None,
    )

    message = calls[0][3]
    assert 'S3CR' not in message
    assert 'TOKEN=***' in message


@pytest.mark.parametrize(
    ('script_args', 'masked_args'),
    [
        (
            ('run', '--command-args', 'verify', '--env', '-T=S3CR3T'),
            'run --command-args verify --env -T=***',
        ),
        (
            ('run', '--command-args', 'verify', '--env', '-T=S3CR3T CI=1'),
            'run --command-args verify --env -T=*** CI=***',
        ),
        (
            ('run', '--command-args', 'verify', '--env', '--timeout=30', 'TOKEN=S3CR3T'),
            'run --command-args verify --env --timeout=*** TOKEN=***',
        ),
        (
            ('run', '--command-args', '--env', 'T=S3CR3T'),
            'run --command-args --env T=***',
        ),
        (
            ('run', '--command-args', '--env=T=S3CR3T'),
            'run --command-args --env=T=***',
        ),
    ],
    ids=[
        'dash-word-with-equals',
        'dash-word-with-space',
        'option-after-env-keeps-pending',
        'command-args-missing',
        'command-args-joined-missing',
    ],
)
def test_each_env_spelling_leaves_no_secret_in_the_records_and_reaches_the_script_unchanged(
    tmp_path: Path, script_args: tuple[str, ...], masked_args: str
) -> None:
    """Every spelling masks its value in ledger and log, while the script receives the raw argv."""
    seen = tmp_path / 'argv.json'
    stub = tmp_path / 'stub_build.py'
    stub.write_text(
        '#!/usr/bin/env python3\n'
        'import json, sys\n'
        f'open({str(seen)!r}, "w", encoding="utf-8").write(json.dumps(sys.argv[1:]))\n'
        'raise SystemExit(1)\n',
        encoding='utf-8',
    )
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(tmp_path, executor, _BUILD_NOTATION, *script_args)

    assert result.returncode == 1
    assert json.loads(seen.read_text(encoding='utf-8')) == list(script_args)
    row = _ledger(tmp_path)[-1]
    ledger_text = (tmp_path / '.plan' / 'work' / 'change-ledger.jsonl').read_text(encoding='utf-8')
    script_log = _script_log(tmp_path)
    assert row['args'] == masked_args
    assert 'S3CR3T' not in ledger_text
    assert masked_args in script_log
    assert 'S3CR3T' not in script_log


def test_a_real_command_args_text_that_starts_with_the_env_word_is_recorded_as_it_is(tmp_path: Path) -> None:
    """A one-argument --command-args text beginning with ``--env `` is not the executor's option."""
    stub = tmp_path / 'stub_build.py'
    stub.write_text('#!/usr/bin/env python3\nprint("status: success")\n', encoding='utf-8')
    executor = _executor(tmp_path, {_BUILD_NOTATION: stub})

    result = _run(
        tmp_path,
        executor,
        _BUILD_NOTATION,
        'run',
        '--command-args',
        '--env A=1 x',
        '--project-dir',
        str(tmp_path),
    )

    assert result.returncode == 0, result.stderr
    row = _ledger(tmp_path)[-1]
    assert row['args'] == f'run --command-args --env A=1 x --project-dir {tmp_path}'
    assert row['command_args'] == '--env A=1 x'


@pytest.mark.parametrize(
    'argv',
    [
        ('run', '--command-args', '--env', 'T=S3CR3T'),
        ('run', '--command-args', '--env=T=S3CR3T'),
        ('run', '--command-args', 'verify', '--env', '-T=S3CR3T'),
    ],
    ids=['missing-before-space-env', 'missing-before-joined-env', 'dash-word-with-equals'],
)
def test_the_real_pyproject_parser_refuses_those_spellings(argv: tuple[str, ...]) -> None:
    """The parser confirms the missing --command-args text and the dash-word refusal."""
    with pytest.raises(SystemExit) as exc:
        parse_ns('plan-marshall', 'build-pyproject', 'pyproject_build.py', *argv, register=False)

    assert exc.value.code == 2


def test_the_real_pyproject_parser_takes_a_dash_word_with_a_space_as_the_env_value() -> None:
    """The control: the same word shape holding a space is accepted as the option value."""
    parsed = parse_ns(
        'plan-marshall',
        'build-pyproject',
        'pyproject_build.py',
        'run',
        '--command-args',
        'verify',
        '--env',
        '-T=S3CR3T CI=1',
        register=False,
    )

    assert parsed.env == ['-T=S3CR3T CI=1']


@pytest.mark.parametrize(
    'following',
    ['--resolved-project-dir=/tmp/x y', '-h=x y', '--env=x y'],
    ids=['resolved-project-dir', 'short-help', 'env'],
)
def test_a_known_run_option_before_an_equals_sign_is_not_a_command_args_value(following: str) -> None:
    """The known-option branch: a declared option spelling beats the space-is-a-value rule."""
    executor = load_executor_module()

    assert executor._command_args_value(['run', '--command-args', following]) is None


def test_an_unknown_dash_word_with_a_space_is_a_command_args_value() -> None:
    """The control differs in the one variable: its pre-= part is not a declared option."""
    executor = load_executor_module()

    assert executor._command_args_value(['run', '--command-args', '-T=S3CR3T CI=1']) == '-T=S3CR3T CI=1'
