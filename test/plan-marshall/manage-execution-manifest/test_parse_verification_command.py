#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Unit tests for the execution_tier verb parser in manage-execution-manifest.py.

``_parse_verification_command`` is the pure parser that extracts ``(verb,
command_args)`` from a Bucket-B build verification command. The compose suites
only ever invoke it via the ``_resolve_command_tier`` stubs with a known-good
command, so its many rejection arms (no executor token, wrong notation prefix,
missing ``run`` subcommand, missing / empty ``--command-args``, unbalanced
quoting) are otherwise unexercised. This module pins every arm directly, plus
``_verb_to_phase_5_step``'s mapping and ``_resolve_command_tier``'s two early
``None`` returns (non-build command, unresolvable executor).

Tier 2 (direct import) — all assertions run against the loaded module with no
subprocess spawn.
"""

import json

import pytest

from conftest import load_script_module

# Tier 2 direct import — resolution by (bundle, skill, script).
_mem = load_script_module(
    'plan-marshall',
    'manage-execution-manifest',
    'manage-execution-manifest.py',
    module_name='_mem_parse_verb',
)

_parse_verification_command = _mem._parse_verification_command
_verb_to_phase_5_step = _mem._verb_to_phase_5_step
_resolve_command_tier = _mem._resolve_command_tier

_EXECUTOR = '.plan/execute-script.py'
_NOTATION = 'plan-marshall:build-pyproject:pyproject_build'


def _build_cmd(command_args_token: str) -> str:
    """Compose a canonical Bucket-B build command with the given args token."""
    return f'python3 {_EXECUTOR} {_NOTATION} run --command-args {command_args_token}'


# =============================================================================
# _parse_verification_command — happy parses
# =============================================================================


class TestParseVerificationCommandHappy:
    """Well-formed build commands parse to (verb, command_args)."""

    def test_verb_and_module(self):
        """A two-token command_args yields the verb plus the verbatim args."""
        cmd = _build_cmd('"verify plan-marshall"')
        assert _parse_verification_command(cmd) == ('verify', 'verify plan-marshall')

    def test_verb_only(self):
        """A single-token command_args yields the verb with no module."""
        cmd = _build_cmd('"coverage"')
        assert _parse_verification_command(cmd) == ('coverage', 'coverage')

    def test_equals_form_command_args(self):
        """The ``--command-args=VALUE`` form parses identically to the spaced form."""
        cmd = f'python3 {_EXECUTOR} {_NOTATION} run --command-args=quality-gate'
        assert _parse_verification_command(cmd) == ('quality-gate', 'quality-gate')

    def test_bare_executor_path_suffix_matches(self):
        """An executor token not ending in ``.plan/...`` still matches via the
        ``execute-script.py`` suffix fallback."""
        cmd = f'python /abs/install/execute-script.py {_NOTATION} run --command-args "verify"'
        assert _parse_verification_command(cmd) == ('verify', 'verify')


# =============================================================================
# _parse_verification_command — rejection arms (return None)
# =============================================================================


class TestParseVerificationCommandRejections:
    """Non-build / malformed commands return None without raising."""

    def test_empty_string(self):
        """An empty command short-circuits to None."""
        assert _parse_verification_command('') is None

    def test_unbalanced_quoting_returns_none(self):
        """A shlex ValueError (unbalanced quote) is caught and returns None."""
        assert _parse_verification_command('python3 "unterminated') is None

    def test_no_executor_token(self):
        """A command with no execute-script.py token is not a build invocation."""
        assert _parse_verification_command('echo hello world') is None

    def test_notation_not_build_prefixed(self):
        """A non-``plan-marshall:build-`` notation returns None."""
        cmd = f'python3 {_EXECUTOR} plan-marshall:manage-files:manage-files list'
        assert _parse_verification_command(cmd) is None

    def test_missing_run_subcommand(self):
        """A build notation whose subcommand is not ``run`` returns None."""
        cmd = f'python3 {_EXECUTOR} {_NOTATION} describe --command-args "verify"'
        assert _parse_verification_command(cmd) is None

    def test_notation_token_absent_after_executor(self):
        """An executor token with nothing following it returns None."""
        assert _parse_verification_command(f'python3 {_EXECUTOR}') is None

    def test_command_args_flag_absent(self):
        """A ``run`` invocation with no ``--command-args`` flag returns None."""
        cmd = f'python3 {_EXECUTOR} {_NOTATION} run'
        assert _parse_verification_command(cmd) is None

    def test_command_args_empty_value(self):
        """A present-but-empty ``--command-args`` value returns None."""
        cmd = _build_cmd('""')
        assert _parse_verification_command(cmd) is None


# =============================================================================
# _verb_to_phase_5_step
# =============================================================================


class TestVerbToPhase5Step:
    """The canonical build verbs map to their bare phase-5 step IDs."""

    @pytest.mark.parametrize(
        'verb,expected',
        [
            ('quality-gate', 'verify:quality-gate'),
            ('verify', 'verify:module-tests'),
            ('module-tests', 'verify:module-tests'),
            ('coverage', 'verify:coverage'),
            ('compile', 'verify:compile'),
            ('test-compile', 'verify:test-compile'),
        ],
    )
    def test_known_verbs_map(self, verb, expected):
        """Each known verb resolves to its mapped step ID."""
        assert _verb_to_phase_5_step(verb) == expected

    def test_unknown_verb_returns_none(self):
        """An unmapped verb (custom build target) resolves to None."""
        assert _verb_to_phase_5_step('package') is None


# =============================================================================
# _resolve_command_tier — early-return arms
# =============================================================================


class TestResolveCommandTierEarlyReturns:
    """_resolve_command_tier returns None before any subprocess for two cases."""

    def test_non_build_command_returns_none_without_subprocess(self, monkeypatch):
        """A command that fails the parser never reaches the executor lookup."""

        # If the executor resolver were consulted, this sentinel would raise.
        def _boom():
            raise AssertionError('_resolve_executor must not run for a non-build command')

        monkeypatch.setattr(_mem, '_resolve_executor', _boom)

        assert _resolve_command_tier('echo not-a-build-command', 'any-plan') is None

    def test_unresolvable_executor_returns_none(self, monkeypatch):
        """A well-formed build command with no resolvable executor returns None."""
        monkeypatch.setattr(_mem, '_resolve_executor', lambda: None)

        cmd = _build_cmd('"verify plan-marshall"')
        assert _resolve_command_tier(cmd, 'any-plan') is None


# =============================================================================
# Orchestrator-tier command args compose a matching phase-5 step
# =============================================================================


class TestOrchestratorCommandArgsComposeMatchingStep:
    """An orchestrator-tier command whose args change the build gets its own step.

    The verb-only step (``verify:module-tests``) would run a different build than
    the profile/module-restricted command, so the composer derives the canonical
    from the command's canonical identity (or its profile when the flag is
    absent), appends the matching ``verify:{canonical}`` step once, and drops the
    command from the task. A plain ``verify`` keeps today's verb mapping, and an
    orchestrator-tier command whose changed args name no canonical stays with the
    task rather than being dropped.
    """

    _E2E_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
        '--command-args "verify -Pe2e -pl web-e2e -am" --canonical e2e'
    )
    _E2E_PROFILE_ONLY_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
        '--command-args "verify -Pe2e -pl web-e2e -am"'
    )
    _PLAIN_VERIFY_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
        '--command-args "verify plan-marshall" --canonical verify'
    )
    _UNCLASSIFIED_ARGS_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args "verify -pl web-e2e -am"'
    )
    _MODULE_RESTRICTED_VERIFY_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
        '--command-args "verify -pl web-e2e -am" --canonical verify'
    )
    _MULTI_PROFILE_E2E_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
        '--command-args "verify -Pe2e,jacoco -pl web-e2e -am"'
    )

    @staticmethod
    def _write_task(tasks_dir, number, commands):
        tasks_dir.mkdir(parents=True, exist_ok=True)
        task_path = tasks_dir / f'TASK-{number:03d}.json'
        task_path.write_text(
            json.dumps({'number': number, 'verification': {'commands': commands}}),
            encoding='utf-8',
        )
        return task_path

    @staticmethod
    def _patch_routing(monkeypatch, tmp_path):
        captured = []
        monkeypatch.setattr(_mem, 'get_plan_dir', lambda pid: tmp_path)
        monkeypatch.setattr(_mem, '_resolve_command_tier', lambda cmd, pid: {'execution_tier': 'orchestrator'})
        monkeypatch.setattr(
            _mem,
            '_invoke_architecture_resolve',
            lambda argv_extra, pid: {'status': 'success', 'executable': 'resolved'},
        )
        monkeypatch.setattr(_mem, '_emit_decision_log', lambda pid, msg: captured.append(msg))
        return captured

    def test_e2e_command_beside_module_tests_step_appends_e2e_step(self, monkeypatch, tmp_path):
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._E2E_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body = {'phase_5': {'verification_steps': ['verify:module-tests']}}
        mutated, pending = _mem._route_task_verification_commands('X', body)
        _mem._persist_task_rewrites(pending)

        assert mutated == 1
        assert body['phase_5']['verification_steps'] == ['verify:module-tests', 'verify:e2e']
        rewritten = json.loads(task_path.read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == []

    def test_profile_alone_derives_the_same_e2e_step(self, monkeypatch, tmp_path):
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._E2E_PROFILE_ONLY_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)
        _mem._persist_task_rewrites(pending)

        assert mutated == 1
        assert body['phase_5']['verification_steps'] == ['verify:e2e']
        rewritten = json.loads(task_path.read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == []

    def test_same_e2e_command_twice_across_tasks_appends_one_step(self, monkeypatch, tmp_path):
        self._write_task(tmp_path / 'tasks', 1, [self._E2E_CMD])
        self._write_task(tmp_path / 'tasks', 2, [self._E2E_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)

        assert mutated == 2
        assert len(pending) == 2
        assert body['phase_5']['verification_steps'] == ['verify:e2e']

    def test_plain_verify_control_keeps_the_module_tests_mapping(self, monkeypatch, tmp_path):
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._PLAIN_VERIFY_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)
        _mem._persist_task_rewrites(pending)

        assert mutated == 1
        assert body['phase_5']['verification_steps'] == ['verify:module-tests']
        rewritten = json.loads(task_path.read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == []

    def test_changed_args_without_a_derivable_canonical_stay_with_the_task(self, monkeypatch, tmp_path):
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._UNCLASSIFIED_ARGS_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)

        assert mutated == 0
        assert pending == []
        assert body['phase_5']['verification_steps'] == []
        unchanged = json.loads(task_path.read_text(encoding='utf-8'))
        assert unchanged['verification']['commands'] == [self._UNCLASSIFIED_ARGS_CMD]

    def test_module_restricted_verify_stays_with_the_task(self, monkeypatch, tmp_path):
        """A module restriction the verb-only step cannot express is kept, not dropped."""
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._MODULE_RESTRICTED_VERIFY_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)

        assert mutated == 0
        assert pending == []
        assert body['phase_5']['verification_steps'] == []
        unchanged = json.loads(task_path.read_text(encoding='utf-8'))
        assert unchanged['verification']['commands'] == [self._MODULE_RESTRICTED_VERIFY_CMD]

    def test_recompose_restores_the_routed_e2e_step_from_task_metadata(self, monkeypatch, tmp_path):
        """A task whose routed command was pruned still re-derives its step on a later compose."""
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._E2E_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        first_body = {}
        _mutated, first_pending = _mem._route_task_verification_commands('X', first_body)
        _mem._persist_task_rewrites(first_pending)
        assert first_body['phase_5']['verification_steps'] == ['verify:e2e']
        rewritten = json.loads(task_path.read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == []
        assert rewritten['verification']['routed_commands'] == [self._E2E_CMD]

        second_body = {}
        second_mutated, second_pending = _mem._route_task_verification_commands('X', second_body)

        assert second_body['phase_5']['verification_steps'] == ['verify:e2e']
        assert second_mutated == 0
        assert second_pending == []

    def test_multi_profile_command_that_no_single_step_covers_stays_with_the_task(self, monkeypatch, tmp_path):
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._MULTI_PROFILE_E2E_CMD])
        self._patch_routing(monkeypatch, tmp_path)

        body = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)

        assert mutated == 0
        assert pending == []
        assert body['phase_5']['verification_steps'] == []
        unchanged = json.loads(task_path.read_text(encoding='utf-8'))
        assert unchanged['verification']['commands'] == [self._MULTI_PROFILE_E2E_CMD]

    def test_unresolved_project_canonical_stays_with_the_task(self, monkeypatch, tmp_path):
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._E2E_CMD])
        self._patch_routing(monkeypatch, tmp_path)
        monkeypatch.setattr(
            _mem,
            '_invoke_architecture_resolve',
            lambda argv_extra, pid: {'status': 'error', 'error': 'command_not_found'},
        )

        body = {}
        mutated, pending = _mem._route_task_verification_commands('X', body)

        assert mutated == 0
        assert pending == []
        assert body['phase_5']['verification_steps'] == []
        unchanged = json.loads(task_path.read_text(encoding='utf-8'))
        assert unchanged['verification']['commands'] == [self._E2E_CMD]

    def test_recompose_tier_change_restores_the_recorded_command(self, monkeypatch, tmp_path):
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._E2E_CMD])
        self._patch_routing(monkeypatch, tmp_path)
        first_body = {}
        _mutated, first_pending = _mem._route_task_verification_commands('X', first_body)
        _mem._persist_task_rewrites(first_pending)

        monkeypatch.setattr(
            _mem,
            '_resolve_command_tier',
            lambda cmd, pid: {'execution_tier': 'per_task', 'bash_timeout_seconds': 300},
        )
        second_body = {}
        _mutated, second_pending = _mem._route_task_verification_commands('X', second_body)
        _mem._persist_task_rewrites(second_pending)

        assert second_body['phase_5']['verification_steps'] == []
        rewritten = json.loads(task_path.read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == [self._E2E_CMD]
        assert 'routed_commands' not in rewritten['verification']

    def test_recompose_resolution_failure_restores_the_recorded_command(self, monkeypatch, tmp_path):
        task_path = self._write_task(tmp_path / 'tasks', 1, [self._E2E_CMD])
        self._patch_routing(monkeypatch, tmp_path)
        first_body = {}
        _mutated, first_pending = _mem._route_task_verification_commands('X', first_body)
        _mem._persist_task_rewrites(first_pending)

        monkeypatch.setattr(_mem, '_resolve_command_tier', lambda cmd, pid: None)
        second_body = {}
        _mutated, second_pending = _mem._route_task_verification_commands('X', second_body)
        _mem._persist_task_rewrites(second_pending)

        assert second_body['phase_5']['verification_steps'] == []
        rewritten = json.loads(task_path.read_text(encoding='utf-8'))
        assert rewritten['verification']['commands'] == [self._E2E_CMD]
        assert 'routed_commands' not in rewritten['verification']


class TestResolveCommandTierUsesCanonicalIdentity:
    """The tier resolve identifies an e2e command by its canonical and carries its module."""

    _E2E_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
        '--command-args "verify -Pe2e -pl web-e2e -am" --canonical e2e'
    )
    _PLAIN_VERIFY_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
        '--command-args "verify plan-marshall" --canonical verify'
    )
    _PROFILE_ONLY_E2E_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
        '--command-args "verify -Pe2e -pl web-e2e -am"'
    )
    _MODULE_LIST_E2E_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
        '--command-args "verify -Pe2e -pl web-a,web-b -am" --canonical e2e'
    )
    _NO_MODULE_CMD = (
        'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
        '--command-args "coverage" --canonical coverage'
    )

    def test_e2e_command_carries_the_pl_module_identity(self, monkeypatch):
        # REWRITTEN (PLAN-LB-215 D1): the previous case asserted the module-less call
        # (``['--command', 'e2e']``), which classified a sub-module command by the root
        # module's canonical. The tier resolve now carries the ``-pl`` module identity.
        calls = []

        def fake_resolve(argv_extra, plan_id):
            calls.append(list(argv_extra))
            return {'execution_tier': 'orchestrator'}

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(self._E2E_CMD, 'any-plan')

        assert result == {'execution_tier': 'orchestrator'}
        assert calls == [['--command', 'e2e', '--module', 'web-e2e']]

    def test_plain_verify_keeps_the_positional_module(self, monkeypatch):
        calls = []

        def fake_resolve(argv_extra, plan_id):
            calls.append(list(argv_extra))
            return {'execution_tier': 'orchestrator'}

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(self._PLAIN_VERIFY_CMD, 'any-plan')

        assert result == {'execution_tier': 'orchestrator'}
        assert calls == [['--command', 'verify', '--module', 'plan-marshall']]

    def test_profile_only_e2e_command_carries_the_module(self, monkeypatch):
        # REWRITTEN (PLAN-LB-215 D1): the module-less expectation pinned the defect;
        # the profile-only e2e command now resolves at its ``-pl`` module as well.
        calls = []

        def fake_resolve(argv_extra, plan_id):
            calls.append(list(argv_extra))
            return {'execution_tier': 'orchestrator'}

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(self._PROFILE_ONLY_E2E_CMD, 'any-plan')

        assert result == {'execution_tier': 'orchestrator'}
        assert calls == [['--command', 'e2e', '--module', 'web-e2e']]

    def test_pl_module_list_resolves_each_selected_module(self, monkeypatch):
        """A comma-separated ``-pl a,b`` list resolves each architecture module in turn."""
        calls = []

        def fake_resolve(argv_extra, plan_id):
            calls.append(list(argv_extra))
            return {'execution_tier': 'orchestrator'}

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(self._MODULE_LIST_E2E_CMD, 'any-plan')

        assert result == {'execution_tier': 'orchestrator'}
        assert calls == [
            ['--command', 'e2e', '--module', 'web-a'],
            ['--command', 'e2e', '--module', 'web-b'],
        ]

    def test_nested_pl_path_maps_to_its_architecture_module_name(self, monkeypatch):
        """A nested path selector resolves its own module name, never an invalid path."""
        cmd = (
            'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
            '--command-args "verify -Pe2e -pl parent/child-module -am" --canonical e2e'
        )
        calls = []

        def fake_resolve(argv_extra, plan_id):
            calls.append(list(argv_extra))
            return {'execution_tier': 'orchestrator'}

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(cmd, 'any-plan')

        assert result == {'execution_tier': 'orchestrator'}
        assert calls == [['--command', 'e2e', '--module', 'child-module']]

    @pytest.mark.parametrize(
        'args',
        ['verify -Pe2e --projects=parent/child-module -am', 'verify -Pe2e --projects parent/child-module -am'],
        ids=['inline', 'separate'],
    )
    def test_projects_forms_use_the_same_selector_normalization(self, monkeypatch, args):
        cmd = (
            'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
            f'--command-args "{args}" --canonical e2e'
        )
        calls = []

        def fake_resolve(argv_extra, plan_id):
            calls.append(list(argv_extra))
            return {'execution_tier': 'orchestrator'}

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(cmd, 'any-plan')

        assert result == {'execution_tier': 'orchestrator'}
        assert calls == [['--command', 'e2e', '--module', 'child-module']]

    def test_pl_inline_form_resolves_each_selected_module(self, monkeypatch):
        cmd = (
            'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
            '--command-args "verify -Pe2e -pl=web-a,web-b -am" --canonical e2e'
        )
        calls = []

        def fake_resolve(argv_extra, plan_id):
            calls.append(list(argv_extra))
            return {'execution_tier': 'orchestrator'}

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(cmd, 'any-plan')

        assert result == {'execution_tier': 'orchestrator'}
        assert calls == [
            ['--command', 'e2e', '--module', 'web-a'],
            ['--command', 'e2e', '--module', 'web-b'],
        ]

    def test_a_multi_module_command_takes_the_orchestrator_handback_if_any_module_needs_it(self, monkeypatch):
        """With mixed module tiers the aggregate command is orchestrator, with the largest bound."""
        by_module = {
            '--module=web-a': {'execution_tier': 'per_task', 'bash_timeout_seconds': 120},
            '--module=web-b': {
                'execution_tier': 'orchestrator',
                'bash_timeout_seconds': 360,
                'exceeds_bash_ceiling': True,
            },
        }

        def fake_resolve(argv_extra, plan_id):
            module = argv_extra[argv_extra.index('--module') + 1]
            return dict(by_module[f'--module={module}'])

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(self._MODULE_LIST_E2E_CMD, 'any-plan')

        assert result['execution_tier'] == 'orchestrator'
        assert result['bash_timeout_seconds'] == 360
        assert result['exceeds_bash_ceiling'] is True

    def test_a_multi_module_command_with_all_per_task_modules_stays_orchestrator(self, monkeypatch):
        """Per-module bounds never cover the combined run, so the aggregate stays orchestrator."""

        def fake_resolve(argv_extra, plan_id):
            return {'execution_tier': 'per_task', 'bash_timeout_seconds': 120}

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(self._MODULE_LIST_E2E_CMD, 'any-plan')

        assert result['execution_tier'] == 'orchestrator'
        assert result['bash_timeout_seconds'] == 120

    @pytest.mark.parametrize(
        'args',
        [
            'verify -Pe2e -pl ,,, -am',
            'verify -Pe2e -pl=,,, -am',
            'verify -Pe2e --projects=,,, -am',
            'verify -Pe2e -pl : -am',
            'verify -Pe2e --projects : -am',
        ],
        ids=['pl-commas', 'pl-inline-commas', 'projects-inline-commas', 'pl-colon', 'projects-colon'],
    )
    def test_an_explicit_empty_module_selector_fails_closed(self, monkeypatch, args):
        """A selector that names no module never degrades to the root canonical."""
        cmd = (
            'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
            f'--command-args "{args}" --canonical e2e'
        )
        calls = []
        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', lambda argv, pid: calls.append(argv) or {})

        assert _resolve_command_tier(cmd, 'any-plan') is None
        assert calls == []

    def test_an_unresolvable_selected_module_fails_closed(self, monkeypatch):
        """One selected module the architecture cannot resolve leaves the command unrouted."""
        by_module = {
            '--module=web-a': {'execution_tier': 'orchestrator'},
            '--module=web-b': None,
        }

        def fake_resolve(argv_extra, plan_id):
            module = argv_extra[argv_extra.index('--module') + 1]
            return by_module[f'--module={module}']

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        assert _resolve_command_tier(self._MODULE_LIST_E2E_CMD, 'any-plan') is None

    def test_maven_multi_goal_command_prefers_pl_over_its_first_goal(self, monkeypatch):
        """``clean install -pl a,b`` selects the modules, never the ``install`` goal."""
        cmd = (
            'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
            '--command-args "clean install -pl web-a,web-b -am" --canonical clean-install'
        )
        calls = []

        def fake_resolve(argv_extra, plan_id):
            calls.append(list(argv_extra))
            return {'execution_tier': 'orchestrator'}

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(cmd, 'any-plan')

        assert result == {'execution_tier': 'orchestrator'}
        assert calls == [
            ['--command', 'clean-install', '--module', 'web-a'],
            ['--command', 'clean-install', '--module', 'web-b'],
        ]

    def test_module_selectors_normalize_to_valid_architecture_module_names(self):
        """Every normalized selector passes the validator the real resolve enforces."""
        from input_validation import validate_module_name

        modules = _mem._modules_from_command_args('verify -Pe2e -pl web-a,web-b -am')
        nested = _mem._modules_from_command_args('verify -Pe2e -pl parent/child-module -am')
        assert modules == ('web-a', 'web-b')
        assert nested == ('child-module',)
        assert _mem._modules_from_command_args('verify -Pe2e -pl ,,, -am') is None
        for module in (*modules, *nested):
            assert validate_module_name(module) == module
        with pytest.raises(ValueError):
            validate_module_name('web-a,web-b')
        with pytest.raises(ValueError):
            validate_module_name('parent/child-module')

    def test_an_invalid_normalized_module_fails_closed_without_resolving(self, monkeypatch):
        calls = []
        cmd = (
            'python3 .plan/execute-script.py plan-marshall:build-maven:maven run '
            '--command-args "verify -Pe2e -pl Web.Bad -am" --canonical e2e'
        )
        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', lambda argv, pid: calls.append(argv) or {})

        assert _resolve_command_tier(cmd, 'any-plan') is None
        assert calls == []

    def test_command_without_a_module_resolves_without_module(self, monkeypatch):
        """A command with no ``-pl`` (and no positional module) stays module-less."""
        calls = []

        def fake_resolve(argv_extra, plan_id):
            calls.append(list(argv_extra))
            return {'execution_tier': 'orchestrator'}

        monkeypatch.setattr(_mem, '_invoke_architecture_resolve', fake_resolve)

        result = _resolve_command_tier(self._NO_MODULE_CMD, 'any-plan')

        assert result == {'execution_tier': 'orchestrator'}
        assert calls == [['--command', 'coverage']]
