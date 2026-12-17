# SPDX-License-Identifier: FSL-1.1-ALv2
"""``compile`` and ``test-compile`` get the orchestrator handback on a short-window target.

PLAN-LB-215 D2: the routing pass now composes ``verify:compile`` /
``verify:test-compile`` phase-5 steps from an orchestrator-tier task command (the
same handback every other build gets — the leaf carries the step id in
``pending_verify_steps[]`` and the orchestrator runs it), and keeps the task
command for a target whose foreground window holds the call. The tier edges are
driven through the production ``_compute_execution_tier_fields`` so the routing
decision follows the real stamp: the Claude 180 s window, a target whose window
equals its ceiling (both a 120 s target that excludes the floor stamp and a 600 s
one that holds it), a target with no ceiling, and an unreadable seam.
"""

import json

import pytest

from conftest import load_script_module

_mem = load_script_module(
    'plan-marshall',
    'manage-execution-manifest',
    'manage-execution-manifest.py',
    module_name='_mem_compile_handback',
)
_arch_build = load_script_module(
    'plan-marshall',
    'manage-architecture',
    '_cmd_client_build.py',
    module_name='_arch_build_compile_handback',
)

_COMPILE_CMD = (
    'python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build '
    "run --command-args 'compile plan-marshall'"
)
_TEST_COMPILE_CMD = (
    'python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build '
    "run --command-args 'test-compile plan-marshall'"
)
#: The buffered floor stamp every engine reports before it has measured a build
#: (Maven/Gradle/npm floor 300 + buffer; pyproject floor 330 + buffer).
_FLOOR_STAMP_SECONDS = 360


@pytest.fixture(autouse=True)
def _clear_arch_resolve_cache():
    _mem._invoke_architecture_resolve_cached.cache_clear()
    yield
    _mem._invoke_architecture_resolve_cached.cache_clear()


def _write_task(tasks_dir, number, commands):
    tasks_dir.mkdir(parents=True, exist_ok=True)
    task_path = tasks_dir / f'TASK-{number:03d}.json'
    task_path.write_text(
        json.dumps({'number': number, 'verification': {'commands': commands}}),
        encoding='utf-8',
    )
    return task_path


def _route_with_fields(monkeypatch, tmp_path, command, fields):
    """Route one task command whose tier resolve returns the production tier fields."""
    task_path = _write_task(tmp_path / 'tasks', 1, [command])
    monkeypatch.setattr(_mem, 'get_plan_dir', lambda pid: tmp_path)
    monkeypatch.setattr(_mem, '_resolve_command_tier', lambda cmd, pid: fields)
    monkeypatch.setattr(_mem, '_emit_decision_log', lambda pid, msg: None)
    body: dict = {}
    mutated, pending = _mem._route_task_verification_commands('X', body)
    _mem._persist_task_rewrites(pending)
    return body, json.loads(task_path.read_text(encoding='utf-8'))


def _fields_at(window, ceiling, stamp=_FLOOR_STAMP_SECONDS, measured=True):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_arch_build, 'HARNESS_FOREGROUND_WINDOW_SECONDS', window)
        patch.setattr(_arch_build, 'HARNESS_BASH_CEILING_SECONDS', ceiling)
        return _arch_build._compute_execution_tier_fields(stamp, measured)


class TestCompileAndTestCompileStepVocabulary:
    """``verify:compile`` / ``verify:test-compile`` are resolvable phase-5 canonical steps."""

    def test_verify_compile_and_verify_test_compile_resolve(self):
        assert _mem._check_step_resolvable('verify:compile', 'phase_5')['resolvable'] is True
        assert _mem._check_step_resolvable('verify:test-compile', 'phase_5')['resolvable'] is True

    def test_compile_and_test_compile_steps_stamp_their_tier(self, monkeypatch):
        monkeypatch.setattr(
            _mem,
            '_invoke_architecture_resolve',
            lambda argv_extra, plan_id: {
                'status': 'success',
                'execution_tier': 'orchestrator',
                'bash_timeout_seconds': _FLOOR_STAMP_SECONDS,
            },
        )
        records = _mem._stamp_phase_5_step_execution_tier('X', ['verify:compile', 'verify:test-compile'])
        assert records == [
            {'step_id': 'verify:compile', 'tier': 'orchestrator'},
            {'step_id': 'verify:test-compile', 'tier': 'orchestrator'},
        ]


class TestCompileHandbackTierEdges:
    """The routing decision follows the production tier fields at each target edge."""

    def test_claude_window_routes_compile_and_test_compile_to_handback(self, monkeypatch, tmp_path):
        fields = _fields_at(window=180, ceiling=600)
        assert fields['execution_tier'] == 'orchestrator'

        body, _ = _route_with_fields(monkeypatch, tmp_path / 'compile', _COMPILE_CMD, fields)
        assert body['phase_5']['verification_steps'] == ['verify:compile']

        body, _ = _route_with_fields(monkeypatch, tmp_path / 'test-compile', _TEST_COMPILE_CMD, fields)
        assert body['phase_5']['verification_steps'] == ['verify:test-compile']

    def test_window_equal_to_ceiling_excluding_the_stamp_still_routes(self, monkeypatch, tmp_path):
        """A target reporting its ceiling as the window (120 s) still routes a 360 s stamp."""
        fields = _fields_at(window=120, ceiling=120)
        assert fields['execution_tier'] == 'orchestrator'

        body, task = _route_with_fields(monkeypatch, tmp_path, _COMPILE_CMD, fields)

        assert body['phase_5']['verification_steps'] == ['verify:compile']
        assert task['verification']['commands'] == []

    def test_window_equal_to_ceiling_holding_the_call_keeps_the_task_command(self, monkeypatch, tmp_path):
        """A target whose window equals its 600 s ceiling holds the 360 s call: task fallback."""
        fields = _fields_at(window=600, ceiling=600)
        assert fields['execution_tier'] == 'per_task'

        body, task = _route_with_fields(monkeypatch, tmp_path, _COMPILE_CMD, fields)

        assert body.get('phase_5', {}).get('verification_steps', []) == []
        assert task['verification']['commands'] == [_COMPILE_CMD]
        assert task['verification']['bash_timeout_seconds'] == _FLOOR_STAMP_SECONDS

    def test_no_ceiling_fails_closed_to_orchestrator_handback(self, monkeypatch, tmp_path):
        fields = _fields_at(window=None, ceiling=None)
        assert fields['execution_tier'] == 'orchestrator'

        body, task = _route_with_fields(monkeypatch, tmp_path, _COMPILE_CMD, fields)

        assert body['phase_5']['verification_steps'] == ['verify:compile']
        assert task['verification']['commands'] == []

    def test_unreadable_seam_fails_closed_to_orchestrator_handback(self, monkeypatch, tmp_path):
        def _boom(*args, **kwargs):
            raise RuntimeError('seam unavailable')

        monkeypatch.setattr(_arch_build, '_runtime_for_target', _boom)
        ceiling, window = _arch_build._resolve_harness_bounds()
        assert (ceiling, window) == (None, None)

        monkeypatch.setattr(_arch_build, 'HARNESS_FOREGROUND_WINDOW_SECONDS', window)
        monkeypatch.setattr(_arch_build, 'HARNESS_BASH_CEILING_SECONDS', ceiling)
        fields = _arch_build._compute_execution_tier_fields(_FLOOR_STAMP_SECONDS, True)
        assert fields['execution_tier'] == 'orchestrator'

        body, task = _route_with_fields(monkeypatch, tmp_path, _COMPILE_CMD, fields)

        assert body['phase_5']['verification_steps'] == ['verify:compile']
        assert task['verification']['commands'] == []
