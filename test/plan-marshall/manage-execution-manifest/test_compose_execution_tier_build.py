# SPDX-License-Identifier: FSL-1.1-ALv2

from _manage_execution_manifest_compose_execution_tier_fixtures import (
    Path,
    _clear_arch_resolve_cache,
    _mem,
    json,
)


class TestBuildPhaseCanonicalHandback:
    """Orchestrator-tier ``compile`` / ``test-compile`` route to their verify steps.

    REWRITTEN (PLAN-LB-215 D2): ``compile`` and ``test-compile`` are resolvable
    canonical-verify steps now. The old carve-out kept an orchestrator-tier
    compile/test-compile command with the task because ``verify:compile`` /
    ``verify:test-compile`` were unresolvable — leaving compile with no
    orchestrator handback on any target whose foreground window the engine floor
    stamp exceeds (the Claude target's 180 s window). The routing pass appends
    ``verify:compile`` / ``verify:test-compile`` to ``phase_5.verification_steps``
    and drops the command from the task, the same handback every other build
    gets; the ``per_task`` arm keeps the task command for a target whose window
    holds the call. The resolvability probe is REAL (``_verify_canonicals_universe``
    over the tree) — only ``_resolve_command_tier`` / ``get_plan_dir`` /
    ``_emit_decision_log`` are patched — so the test exercises the same gate the
    composer uses.

    Matched-pair controls: ``module-tests`` still routes; the custom-verb half
    (``perf-suite`` still routes and fails loud) and the per-task arm guard the
    routing from being over-broad.
    """

    _COMPILE_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build '
        "run --command-args 'compile plan-marshall'"
    )
    _TEST_COMPILE_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build '
        "run --command-args 'test-compile plan-marshall'"
    )
    _MODULE_TESTS_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build '
        "run --command-args 'module-tests plan-marshall'"
    )
    _CUSTOM_VERB_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build '
        "run --command-args 'perf-suite plan-marshall'"
    )

    @staticmethod
    def _write_task(tasks_dir: Path, number: int, commands: list) -> Path:
        tasks_dir.mkdir(parents=True, exist_ok=True)
        task_path = tasks_dir / f'TASK-{number:03d}.json'
        task_path.write_text(
            json.dumps({'number': number, 'verification': {'commands': commands}}),
            encoding='utf-8',
        )
        return task_path

    @staticmethod
    def _patch_routing(monkeypatch, tmp_path: Path, tier_result: dict | None = None) -> list[str]:
        """Point the router at ``tmp_path`` with an all-orchestrator (or supplied) classifier."""
        captured: list[str] = []
        result = tier_result if tier_result is not None else {'execution_tier': 'orchestrator'}
        monkeypatch.setattr(_mem, 'get_plan_dir', lambda pid: tmp_path)
        monkeypatch.setattr(_mem, '_resolve_command_tier', lambda cmd, pid: result)
        monkeypatch.setattr(_mem, '_emit_decision_log', lambda pid, msg: captured.append(msg))
        return captured

    def test_compile_routes_to_verify_compile(self, monkeypatch, tmp_path):
        """An orchestrator-tier ``compile`` command composes ``verify:compile`` and leaves the task."""
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._COMPILE_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body: dict = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)
        _mem._persist_task_rewrites(pending)

        assert mutated == 1
        assert body['phase_5']['verification_steps'] == ['verify:compile']
        rewritten = json.loads(task_path.read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == []
        # The step id the orchestrator handback names is a resolvable phase-5 step.
        assert _mem.check_emitted_steps_resolvable(body['phase_5']['verification_steps'], [], {}, None) is None

    def test_test_compile_routes_to_verify_test_compile(self, monkeypatch, tmp_path):
        """An orchestrator-tier ``test-compile`` command composes ``verify:test-compile``."""
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._TEST_COMPILE_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body: dict = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)
        _mem._persist_task_rewrites(pending)

        assert mutated == 1
        assert body['phase_5']['verification_steps'] == ['verify:test-compile']
        rewritten = json.loads(task_path.read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == []
        assert _mem.check_emitted_steps_resolvable(body['phase_5']['verification_steps'], [], {}, None) is None

    def test_per_task_compile_keeps_the_task_command(self, monkeypatch, tmp_path):
        """Control: a target whose window holds the call keeps compile with the task."""
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._COMPILE_CMD])
        self._patch_routing(
            monkeypatch,
            tmp_path,
            {'execution_tier': 'per_task', 'bash_timeout_seconds': 360},
        )

        body: dict = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)
        _mem._persist_task_rewrites(pending)

        assert mutated == 1
        assert body.get('phase_5', {}).get('verification_steps', []) == []
        rewritten = json.loads(task_path.read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == [self._COMPILE_CMD]
        assert rewritten['verification']['bash_timeout_seconds'] == 360

    def test_module_tests_still_routes(self, monkeypatch, tmp_path):
        """Routable control: ``module-tests`` still hoists to ``verify:module-tests``."""
        self._write_task(tmp_path / 'tasks', 1, [self._MODULE_TESTS_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body: dict = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)
        _mem._persist_task_rewrites(pending)

        assert mutated == 1
        assert body['phase_5']['verification_steps'] == ['verify:module-tests']

    def test_custom_verb_still_routes_and_fails_loud(self, monkeypatch, tmp_path):
        """Control: a non-canonical custom verb still routes to ``verify:{verb}``.

        The carve-out is restricted to KNOWN canonical commands, so ``perf-suite``
        (not in the vocabulary registry) keeps the pre-existing generalize-and-drop
        behaviour rather than being swept up as "kept with the task".
        """
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._CUSTOM_VERB_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body: dict = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)
        _mem._persist_task_rewrites(pending)

        assert mutated == 1
        assert body['phase_5']['verification_steps'] == ['verify:perf-suite']
        rewritten = json.loads(task_path.read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == []

    def test_mixed_task_composes_without_unresolvable_step(self, monkeypatch, tmp_path):
        """A task carrying ``compile`` and ``module-tests`` composes both resolvable steps."""
        self._write_task(tmp_path / 'tasks', 1, [self._COMPILE_CMD, self._MODULE_TESTS_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body: dict = {}
        _mem._route_task_verification_commands('X', body)

        phase_5_steps = body['phase_5']['verification_steps']
        assert phase_5_steps == ['verify:compile', 'verify:module-tests']
        # The FINAL emitted phase-5 list resolves — no unresolvable_step.
        assert _mem.check_emitted_steps_resolvable(phase_5_steps, [], {}, None) is None
