# SPDX-License-Identifier: FSL-1.1-ALv2
"""The footprint pre-filter keeps a routed e2e step and still filters other routed steps.

PLAN-LB-215 D1 (PLAN-LB-209 L3-1): the orchestrator-tier routing pass moves an e2e
command out of its task and appends ``verify:e2e``; the footprint pre-filter that runs
after it then drops that step when the live, non-empty footprint carries no e2e-role
path, so the declared e2e build vanishes (no step and no task command). A routed e2e
step is kept through the pre-filter; a routed non-e2e gated step is still pre-filtered.
"""

import json

from conftest import load_script_module

_mem = load_script_module(
    'plan-marshall',
    'manage-execution-manifest',
    'manage-execution-manifest.py',
    module_name='_mem_routed_e2e_prefilter',
)

_E2E_CMD = (
    'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
    '--command-args "verify -Pe2e -pl web-e2e -am" --canonical e2e'
)
_INTEGRATION_CMD = (
    'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
    '--command-args "verify -Pintegration-tests -pl core -am" --canonical integration-tests'
)


def _write_task(tasks_dir, number, commands):
    tasks_dir.mkdir(parents=True, exist_ok=True)
    task_path = tasks_dir / f'TASK-{number:03d}.json'
    task_path.write_text(
        json.dumps({'number': number, 'verification': {'commands': commands}}),
        encoding='utf-8',
    )
    return task_path


def _patch_orchestrator_routing(monkeypatch, tmp_path):
    monkeypatch.setattr(_mem, 'get_plan_dir', lambda pid: tmp_path)
    monkeypatch.setattr(_mem, '_resolve_command_tier', lambda cmd, pid: {'execution_tier': 'orchestrator'})
    monkeypatch.setattr(
        _mem,
        '_invoke_architecture_resolve',
        lambda argv_extra, pid: {'status': 'success', 'executable': 'resolved'},
    )
    monkeypatch.setattr(_mem, '_emit_decision_log', lambda pid, msg: None)


def _patch_footprint(monkeypatch, footprint):
    monkeypatch.setattr(_mem, '_resolve_footprint', lambda pid: list(footprint))


class TestRoutedE2eStepSurvivesPreFilter:
    """A step appended by orchestrator-tier routing is kept through the pre-filter."""

    def test_routed_e2e_step_kept_when_footprint_lacks_e2e_role(self, monkeypatch, tmp_path):
        _write_task(tmp_path / 'tasks', 1, [_E2E_CMD])
        _patch_orchestrator_routing(monkeypatch, tmp_path)
        _patch_footprint(monkeypatch, ['docs/guide.md'])

        body = {'phase_5': {'verification_steps': ['verify:module-tests']}}
        routed: set[str] = set()
        _mem._route_task_verification_commands('X', body, routed_steps=routed)
        assert body['phase_5']['verification_steps'] == ['verify:module-tests', 'verify:e2e']

        kept, dropped = _mem._apply_canonical_verify_inactive(
            list(body['phase_5']['verification_steps']), 'X', {}, routed_steps=routed
        )

        assert kept == ['verify:module-tests', 'verify:e2e']
        assert dropped == []

    def test_routed_e2e_step_kept_on_empty_footprint(self, monkeypatch, tmp_path):
        _write_task(tmp_path / 'tasks', 1, [_E2E_CMD])
        _patch_orchestrator_routing(monkeypatch, tmp_path)
        _patch_footprint(monkeypatch, [])

        body: dict = {}
        routed: set[str] = set()
        _mem._route_task_verification_commands('X', body, routed_steps=routed)

        kept, dropped = _mem._apply_canonical_verify_inactive(
            list(body['phase_5']['verification_steps']), 'X', {}, routed_steps=routed
        )

        assert kept == ['verify:e2e']
        assert dropped == []

    def test_unrouted_e2e_step_is_still_dropped(self, monkeypatch):
        """Matched control: the same footprint still drops a matrix-composed e2e step."""
        _patch_footprint(monkeypatch, ['docs/guide.md'])

        kept, dropped = _mem._apply_canonical_verify_inactive(['verify:e2e'], 'X', {})

        assert kept == []
        assert dropped == ['verify:e2e']

    def test_prefixed_routed_e2e_step_is_kept_when_routed_steps_is_bare(self, monkeypatch):
        """The exemption canonicalizes the step key on both sides."""
        _patch_footprint(monkeypatch, ['docs/guide.md'])

        kept, dropped = _mem._apply_canonical_verify_inactive(
            ['default:verify:e2e'], 'X', {}, routed_steps={'verify:e2e'}
        )

        assert kept == ['default:verify:e2e']
        assert dropped == []

    def test_routed_non_e2e_gated_step_is_still_prefiltered(self, monkeypatch, tmp_path):
        """A routed non-e2e gated step goes through the pre-filter unchanged."""
        _write_task(tmp_path / 'tasks', 1, [_INTEGRATION_CMD])
        _patch_orchestrator_routing(monkeypatch, tmp_path)
        _patch_footprint(monkeypatch, ['docs/guide.md'])

        body: dict = {}
        routed: set[str] = set()
        _mem._route_task_verification_commands('X', body, routed_steps=routed)
        assert body['phase_5']['verification_steps'] == ['verify:integration-tests']

        kept, dropped = _mem._apply_canonical_verify_inactive(
            list(body['phase_5']['verification_steps']), 'X', {}, routed_steps=routed
        )

        assert kept == []
        assert dropped == ['verify:integration-tests']

    def test_task_that_keeps_its_command_records_no_routed_step(self, monkeypatch, tmp_path):
        """A per-task command stays with the task and marks no routed step."""
        _write_task(tmp_path / 'tasks', 1, [_E2E_CMD])
        _patch_orchestrator_routing(monkeypatch, tmp_path)
        monkeypatch.setattr(
            _mem,
            '_resolve_command_tier',
            lambda cmd, pid: {'execution_tier': 'per_task', 'bash_timeout_seconds': 120},
        )

        body: dict = {}
        routed: set[str] = set()
        _mem._route_task_verification_commands('X', body, routed_steps=routed)

        assert routed == set()
        assert body['phase_5']['verification_steps'] == []
        rewritten = json.loads((tmp_path / 'tasks' / 'TASK-001.json').read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == [_E2E_CMD]
