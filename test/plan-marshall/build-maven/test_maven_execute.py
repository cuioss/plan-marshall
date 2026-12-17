#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for _maven_execute.py.

Tests the Maven execution config and factory-generated functions.
"""

import os
from argparse import Namespace
from pathlib import Path

import pytest

from conftest import load_script_module

_maven_execute_mod = load_script_module('plan-marshall', 'build-maven', '_maven_execute.py', '_maven_execute')
_maven_cmd_parse_mod = load_script_module(
    'plan-marshall', 'build-maven', '_maven_cmd_parse.py', '_maven_cmd_parse_for_execute'
)
_maven_discover_mod = load_script_module(
    'plan-marshall', 'build-maven', '_maven_cmd_discover.py', '_maven_cmd_discover_for_execute'
)

import _build_execute_factory as _factory  # noqa: E402

_CONFIG = _maven_execute_mod._CONFIG
execute_direct = _maven_execute_mod.execute_direct

#: The plan these builds are attributed to. ``plan_id`` is keyword-only and
#: mandatory on the factory-generated ``execute_direct``.
_PLAN_ID = 'maven-execute-test-plan'

# =============================================================================
# Config Tests
# =============================================================================


def test_config_tool_name():
    """Config has correct tool name."""
    assert _CONFIG.tool_name == 'maven'


def test_config_wrapper_names():
    """Config has correct wrapper names for Maven."""
    assert _CONFIG.unix_wrapper == 'mvnw'
    assert _CONFIG.windows_wrapper == 'mvnw.cmd'
    assert _CONFIG.system_fallback == 'mvn'


def test_config_default_timeout():
    """Config has 300s default timeout (unified across all build skills)."""
    assert _CONFIG.default_timeout == 300


def test_config_declares_the_outer_floor_as_a_literal_300(tmp_path, monkeypatch):
    """Maven declares its own outer floor explicitly, and it reaches the executor.

    The floor is asserted as the LITERAL ``300`` rather than as an equality
    against ``DEFAULT_BUILD_TIMEOUT``: the two happen to coincide today, so an
    equality assertion would keep passing vacuously if that constant later
    moved, silently un-pinning the declared floor this case exists to guard.

    Both halves matter — declaring the constant is worthless if it never
    reaches ``execute_direct_base``, so the second half proves the wiring by
    capturing the ``min_timeout`` kwarg the executor actually receives.
    """
    assert _maven_execute_mod.MAVEN_OUTER_FLOOR_SECONDS == 300
    assert _CONFIG.min_timeout == 300

    monkeypatch.setenv('PLAN_BASE_DIR', str(tmp_path))
    calls = []

    def _recorder(**kwargs):
        calls.append(kwargs)
        return {'status': 'success', 'exit_code': 0, 'duration_seconds': 0, 'log_file': '', 'command': 'mvn verify'}

    monkeypatch.setattr(_factory, 'execute_direct_base', _recorder)

    execute_direct(args='verify', command_key='maven:verify', project_dir=str(tmp_path), plan_id=_PLAN_ID)

    assert calls[0]['min_timeout'] == 300


def test_config_capture_strategy():
    """Config uses Maven log flag strategy."""
    from _build_execute import CaptureStrategy

    assert _CONFIG.capture_strategy == CaptureStrategy.TOOL_LOG_FLAG


# =============================================================================
# Command Key Function
# =============================================================================


def test_command_key_fn_verify():
    """Extracts 'verify' from args."""
    assert _CONFIG.command_key_fn('verify') == 'verify'


def test_command_key_fn_clean_install():
    """Scope-aware: full args normalized to underscores."""
    assert _CONFIG.command_key_fn('clean install') == 'clean_install'


def test_command_key_fn_module_tests():
    """Scope-aware: module scope preserved in key to avoid cross-scope collisions."""
    assert _CONFIG.command_key_fn('test -pl core') == 'test__pl_core'


def test_command_key_fn_empty():
    """Returns 'default' for empty args."""
    assert _CONFIG.command_key_fn('') == 'default'


# =============================================================================
# Scope Function
# =============================================================================


def test_scope_fn_default_no_pl():
    """Scope is 'default' when no -pl argument."""
    assert _CONFIG.scope_fn('verify') == 'default'


def test_scope_fn_extracts_module():
    """Extracts module name from -pl argument."""
    assert _CONFIG.scope_fn('verify -pl core-api') == 'core-api'


def test_scope_fn_pl_equals():
    """Handles -pl=module form."""
    assert _CONFIG.scope_fn('verify -pl=my-module') == 'my-module'


# =============================================================================
# Build Command Function
# =============================================================================


def test_build_command_fn():
    """Builds command with -l flag for log file."""
    cmd_parts, cmd_str = _CONFIG.build_command_fn('./mvnw', 'verify', '/tmp/log.log')
    assert cmd_parts == ['./mvnw', '-l', '/tmp/log.log', 'verify']
    assert '-l' in cmd_str
    assert '/tmp/log.log' in cmd_str


def test_build_command_fn_with_module():
    """Includes module argument in command."""
    cmd_parts, cmd_str = _CONFIG.build_command_fn('./mvnw', 'test -pl core', '/tmp/log.log')
    assert cmd_parts == ['./mvnw', '-l', '/tmp/log.log', 'test', '-pl', 'core']


# =============================================================================
# Wrapper Resolution and Execution
# =============================================================================


def test_config_has_no_require_wrapper_knob():
    """The require_wrapper gate is removed — ExecuteConfig no longer carries it,
    so Maven auto-detects the wrapper and falls back to the system binary."""
    assert not hasattr(_CONFIG, 'require_wrapper')


def test_execute_direct_absent_wrapper_resolves_system_binary(tmp_path, monkeypatch):
    """execute_direct auto-resolves to the system 'mvn' binary when running in an
    empty directory: with the gate removed, an absent mvnw falls back to the
    system binary with no wrapper-not-found error and no FileNotFoundError during
    resolution."""
    # Pin PLAN_BASE_DIR so the shared learned-timeout machinery
    # (run_config.timeout_set) writes into tmp_path, not the real repo-local
    # run-configuration.json.
    monkeypatch.setenv('PLAN_BASE_DIR', str(tmp_path))

    calls = []

    def _recorder(**kwargs):
        calls.append(kwargs)
        return {'status': 'success', 'exit_code': 0, 'duration_seconds': 0, 'log_file': '', 'command': 'mvn verify'}

    monkeypatch.setattr(_factory, 'execute_direct_base', _recorder)

    # Empty tmp_path has no mvnw — resolution falls back to the system 'mvn'.
    result = execute_direct(
        args='verify',
        command_key='maven:verify',
        project_dir=str(tmp_path),
        plan_id=_PLAN_ID,
    )
    assert result['status'] == 'success'
    assert calls[0]['wrapper'] == 'mvn'


def test_execute_direct_resolves_present_wrapper(tmp_path, monkeypatch):
    """With a present mvnw, resolution prefers the project wrapper ./mvnw."""
    monkeypatch.setenv('PLAN_BASE_DIR', str(tmp_path))
    (tmp_path / 'mvnw').write_text('#!/bin/sh\n')

    calls = []

    def _recorder(**kwargs):
        calls.append(kwargs)
        return {'status': 'success', 'exit_code': 0, 'duration_seconds': 0, 'log_file': '', 'command': './mvnw verify'}

    monkeypatch.setattr(_factory, 'execute_direct_base', _recorder)

    result = execute_direct(args='verify', command_key='maven:verify', project_dir=str(tmp_path), plan_id=_PLAN_ID)

    assert result['status'] == 'success'
    assert calls[0]['wrapper'] == './mvnw'


# =============================================================================
# A -Dtest selector that matched nothing is never green
# =============================================================================
#
# The decision lives on the RUN path, not in the parser alone: Surefire can end
# a selector miss with exit 0 (``-Dsurefire.failIfNoSpecifiedTests=false``), so
# a parser verdict that the emit choke point never reads would still let the run
# report ``success``.

apply_selector_miss_guard = _maven_execute_mod.apply_selector_miss_guard
apply_zero_test_guard = _maven_execute_mod.apply_zero_test_guard
TEST_SELECTOR_MATCHED_NOTHING = _maven_execute_mod.TEST_SELECTOR_MATCHED_NOTHING
TEST_LOG_UNREADABLE = _maven_execute_mod.TEST_LOG_UNREADABLE
TEST_RUN_EXECUTED_NOTHING = _maven_execute_mod.TEST_RUN_EXECUTED_NOTHING

_LOG_TEST_DATA = Path(__file__).parent / 'fixtures' / 'log-test-data'

_SELECTOR_COMMAND = 'mvnw test -Dtest=Awaits#runs'

#: The same run when the selector comes from `.mvn/maven.config`, `MAVEN_OPTS`
#: or a profile: Surefire still names the pattern, the command line does not.
_NO_COMMAND_SELECTOR = 'mvnw test -f ./pom.xml'

_COMPILER_ERROR = '/home/dev/probe/c/src/main/java/probe/c/Broken.java:[5,9] cannot find symbol'


def _run_result(log_name: str, *, status: str, exit_code: int, command: str = _SELECTOR_COMMAND) -> dict:
    """A build result shaped like the executor's, pointing at one log fixture."""
    return {
        'status': status,
        'exit_code': exit_code,
        'duration_seconds': 3,
        'log_file': str(_LOG_TEST_DATA / log_name),
        'command': command,
    }


def test_dtest_run_with_zero_executed_tests_is_not_success():
    """A ``-Dtest`` run that executed no test is reported as the named reason, never green."""
    guarded = apply_selector_miss_guard(_run_result('maven-dtest-zero-executed.log', status='success', exit_code=0))

    assert guarded['status'] != 'success'
    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_SELECTOR_MATCHED_NOTHING)


def test_control_dtest_run_with_an_executed_test_stays_success():
    """CONTROL: the same command beside a run that executed a test keeps its success."""
    result = _run_result('maven-dtest-one-executed.log', status='success', exit_code=0)

    assert apply_selector_miss_guard(result) is result


def test_selector_miss_goal_failure_becomes_the_named_reason_not_a_build_failure():
    """Surefire's own goal failure is carried as the named reason, not as a red build."""
    guarded = apply_selector_miss_guard(_run_result('maven-selector-miss.log', status='error', exit_code=1))

    assert guarded['status'] == 'indeterminate'
    assert TEST_SELECTOR_MATCHED_NOTHING in guarded['message']
    assert 'Awaits#runs' in guarded['message']


def test_control_a_real_failure_after_a_zero_test_module_keeps_its_failure(tmp_path):
    """CONTROL: a later real failure is not relabelled as a selector miss.

    The zero-collected shape is an exit-0 shape. In a reactor an earlier module
    can print `Tests run: 0` and a later one then fail to compile; only
    Surefire's explicit goal failure may claim a miss on a failed build, or the
    real failure — and its findings — would be hidden.
    """
    # Arrange
    log_file = tmp_path / 'zero-then-compile-failure.log'
    log_file.write_text(
        '[INFO] --- surefire:3.5.2:test (default-test) @ a ---\n'
        '[INFO] Results:\n'
        '[WARNING] Tests run: 0, Failures: 0, Errors: 0, Skipped: 0\n'
        f'[ERROR] {_COMPILER_ERROR}\n'
        '[INFO] BUILD FAILURE\n',
        encoding='utf-8',
    )
    result = {
        'status': 'error',
        'exit_code': 1,
        'duration_seconds': 5,
        'log_file': str(log_file),
        'command': _SELECTOR_COMMAND,
    }

    # Act
    guarded = apply_selector_miss_guard(result)

    # Assert
    assert guarded is result
    assert guarded['status'] == 'error'


def test_control_a_mixed_reactor_keeps_the_other_modules_failure(tmp_path):
    """CONTROL: a selector miss beside another module's real failure does not claim the run.

    ``--fail-at-end`` lets a reactor finish other modules after one fails. When
    the log carries BOTH a selector miss and a real failure, converting the run
    to ``indeterminate`` would drop the other module's errors and findings.
    """
    # Arrange
    log_file = tmp_path / 'mixed-failure.log'
    log_file.write_text(
        '[ERROR] Failed to execute goal org.apache.maven.plugins:maven-surefire-plugin:3.5.2:test '
        '(default-test) on project b: No tests matching pattern "Awaits#runs" were executed! '
        '(Set -Dsurefire.failIfNoSpecifiedTests=false to ignore this error.)\n'
        '[ERROR] Tests run: 3, Failures: 1, Errors: 0, Skipped: 0, Time elapsed: 0.02 s <<< FAILURE! '
        '-- in probe.other.OtherTest\n'
        '[INFO] BUILD FAILURE\n',
        encoding='utf-8',
    )
    result = {
        'status': 'error',
        'exit_code': 1,
        'duration_seconds': 5,
        'log_file': str(log_file),
        'command': _SELECTOR_COMMAND,
    }

    # Act
    guarded = apply_selector_miss_guard(result)

    # Assert — the real failure keeps the build-failure path.
    assert guarded is result
    assert guarded['status'] == 'error'


def test_execute_direct_is_wired_to_the_guard(tmp_path, monkeypatch):
    """The guard is REACHED by the executor, not merely available beside it.

    Every other case here calls ``apply_selector_miss_guard`` directly, so
    dropping ``wrap_execute_fn`` from the factory call would leave them all
    green while the guard went dead. This one drives the module's own
    ``execute_direct`` end to end.
    """
    monkeypatch.setenv('PLAN_BASE_DIR', str(tmp_path))
    (tmp_path / 'mvnw').write_text('#!/bin/sh\n')

    def _recorder(**kwargs):
        return {
            'status': 'success',
            'exit_code': 0,
            'duration_seconds': 1,
            'log_file': str(_LOG_TEST_DATA / 'maven-dtest-zero-executed.log'),
            'command': f'./mvnw -l /tmp/maven.log {_SELECTOR_COMMAND}',
            'wrapper': './mvnw',
            'command_key': 'maven:test',
            'project_dir': str(tmp_path),
            'timeout_used_seconds': 300,
        }

    monkeypatch.setattr(_factory, 'execute_direct_base', _recorder)

    result = execute_direct(
        args='test -Dtest=Awaits#runs',
        command_key='maven:test',
        project_dir=str(tmp_path),
        plan_id=_PLAN_ID,
    )

    assert result['status'] == 'indeterminate'
    assert TEST_SELECTOR_MATCHED_NOTHING in result['message']
    assert result['wrapper'] == './mvnw', 'the executor fields travel with the verdict'
    assert result['command_key'] == 'maven:test'
    assert result['project_dir'] == str(tmp_path)
    assert result['timeout_used_seconds'] == 300, 'fields the guard does not replace are carried'


def test_fae_reactor_keeps_a_real_failure_beside_a_selector_miss():
    """A `-fae` reactor's compile failure is not dropped for another module's miss.

    The compile error `';' expected` matches no category pattern, so it is filed
    as `other` — a real failure all the same. Relabelling the whole run as a
    selector miss would hide it and the finding it produces.
    """
    result = _run_result('maven-fae-compile-failure-and-selector-miss.log', status='error', exit_code=1)

    guarded = apply_selector_miss_guard(result)

    assert guarded is result, 'the real failure keeps the build-failure path'
    assert guarded['status'] == 'error'
    issues, _, _ = _maven_execute_mod.parse_log(result['log_file'])
    assert any("';' expected" in issue.message for issue in issues), (
        'the compile error must survive as an issue, or the run keeps no row to report'
    )


def test_selector_miss_without_a_command_selector_names_the_pattern_from_the_log():
    """The reason names the pattern the runner printed when the command shows none."""
    result = _run_result(
        'maven-maven-config-selector-miss.log', status='error', exit_code=1, command=_NO_COMMAND_SELECTOR
    )

    guarded = apply_selector_miss_guard(result)

    assert guarded['status'] == 'indeterminate'
    assert "'Awaits#runs'" in guarded['message'], guarded['message']


def test_control_a_green_run_without_a_selector_does_not_read_the_log(tmp_path):
    """CONTROL: no selector in play means no miss to look for, on a green run.

    Surefire/Failsafe print their miss line only on the failure path, so an exit-0
    miss reaches the cut as a zero-collected summary — the zero-test guard's
    question. Reading the log of every green build would buy nothing.
    """
    result = {
        'status': 'success',
        'exit_code': 0,
        'duration_seconds': 3,
        'log_file': str(tmp_path / 'never-read.log'),
        'command': _NO_COMMAND_SELECTOR,
    }

    assert apply_selector_miss_guard(result) is result


def test_reactor_selector_miss_beside_an_executed_module_says_what_the_run_did():
    """A partial reactor miss does not claim the run executed nothing.

    Surefire prints its "No tests matching pattern" line only on the failure
    path, so the partial shape is a FAILING reactor: module a ran its tests and
    module b's scan was empty. The reason must carry that, not "executed
    nothing".
    """
    result = _run_result('maven-reactor-selector-miss-one-module.log', status='error', exit_code=1)

    guarded = apply_selector_miss_guard(result)

    assert guarded['status'] == 'indeterminate'
    assert "'Awaits#runs'" in guarded['message']
    assert 'executed nothing' not in guarded['message'], (
        'module a ran three tests, so claiming the run executed nothing is untrue of it'
    )
    assert '3 test(s)' in guarded['message'], guarded['message']


def test_an_unrelated_warning_beside_a_miss_does_not_block_the_named_reason(tmp_path):
    """A `[WARNING]` that is no failure must not stop the miss being named.

    Maven prints assorted `[WARNING]` lines (a corrupted-stdout notice, say) that
    match no category and file as `other`. They are not failures, so a miss beside
    them is still the named reason; only an `[ERROR]`-level line or a failure
    category keeps the build-failure result.
    """
    log_file = tmp_path / 'miss-and-warning.log'
    log_file.write_text(
        '[WARNING] Corrupted STDOUT by directly writing to native stream in forked JVM 1.\n'
        '[ERROR] Failed to execute goal org.apache.maven.plugins:maven-surefire-plugin:3.5.2:test '
        '(default-test) on project b: No tests matching pattern "Awaits#runs" were executed!\n'
        '[INFO] BUILD FAILURE\n',
        encoding='utf-8',
    )
    result = {
        'status': 'error',
        'exit_code': 1,
        'duration_seconds': 4,
        'log_file': str(log_file),
        'command': _SELECTOR_COMMAND,
    }

    guarded = apply_selector_miss_guard(result)

    assert guarded['status'] == 'indeterminate'
    assert TEST_SELECTOR_MATCHED_NOTHING in guarded['message']


def test_exit_zero_config_selector_miss_is_detected_without_a_command_selector():
    """An exit-0 miss with no command selector is caught by the zero-test guard.

    Surefire prints its pattern line only on the failure path, so an exit-0 miss
    (`.mvn/maven.config` + `failIfNoSpecifiedTests=false`) leaves a zero-collected
    summary and no message. The zero-test guard is what refuses it — without
    naming a pattern, which the log does not carry.
    """
    result = _run_result('maven-zero-tests-executed.log', status='success', exit_code=0, command=_NO_COMMAND_SELECTOR)

    assert apply_selector_miss_guard(result) is result
    guarded = apply_zero_test_guard(result, 'test')
    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING)


def test_control_a_selector_miss_that_ran_nothing_still_says_so():
    """CONTROL: the lone exit-0 miss keeps its 'executed nothing' wording."""
    guarded = apply_selector_miss_guard(_run_result('maven-dtest-zero-executed.log', status='success', exit_code=0))

    assert guarded['status'] == 'indeterminate'
    assert 'executed nothing' in guarded['message']


def test_unreadable_log_on_a_zero_exit_dtest_run_is_indeterminate(tmp_path):
    """No readable log is no evidence, so a `-Dtest` run cannot be green."""
    result = {
        'status': 'success',
        'exit_code': 0,
        'duration_seconds': 2,
        'log_file': str(tmp_path / 'missing.log'),
        'command': _SELECTOR_COMMAND,
    }

    guarded = apply_selector_miss_guard(result)

    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_LOG_UNREADABLE)


def test_control_unreadable_log_on_a_failed_build_keeps_its_failure(tmp_path):
    """CONTROL: a failed build stays failed when its log cannot be read."""
    result = {
        'status': 'error',
        'exit_code': 1,
        'duration_seconds': 2,
        'log_file': str(tmp_path / 'missing.log'),
        'command': _SELECTOR_COMMAND,
    }

    assert apply_selector_miss_guard(result) is result


# =============================================================================
# A test-phase run that executed no test is never green
# =============================================================================


def test_zero_test_run_is_not_success():
    """A `test` run whose summary collected nothing is the named reason."""
    result = _run_result('maven-zero-tests-executed.log', status='success', exit_code=0, command='mvnw test')

    guarded = apply_zero_test_guard(result, 'test')

    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING)


def test_test_run_with_no_summary_at_all_is_not_success():
    """A `test` run that produced no test summary collected and ran nothing.

    This is the shape a bare `pom` aggregator produces: `mvn test` there runs no
    Surefire execution at all and exits 0, which no gate may credit as a green
    test run.
    """
    result = _run_result('maven-test-no-summary.log', status='success', exit_code=0, command='mvnw test')

    guarded = apply_zero_test_guard(result, 'test')

    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING)


def test_control_test_run_with_an_executed_test_stays_success():
    """CONTROL: a `test` run that executed tests keeps its success."""
    result = _run_result('maven-success-real.log', status='success', exit_code=0, command='mvnw test')

    assert apply_zero_test_guard(result, 'test') is result


def test_control_a_verify_run_without_a_test_summary_stays_success():
    """CONTROL: only a leading test-phase goal is a test run.

    A `verify` run also executes tests, but its purpose is the gate; a project
    that has no test to run there is legitimately green.
    """
    result = _run_result('maven-test-no-summary.log', status='success', exit_code=0, command='mvnw verify')

    assert apply_zero_test_guard(result, 'verify -Ppre-commit') is result


def test_control_a_package_run_without_a_test_summary_stays_success():
    """CONTROL: `package` without a summary is a build run that reported no tests.

    Only a `package` run whose log NAMES a zero population is evidence; the
    package phase is also the plain package canonical, not only the test ladder
    of a reactor-test-artifact consumer.
    """
    result = _run_result('maven-test-no-summary.log', status='success', exit_code=0, command='mvnw package')

    assert apply_zero_test_guard(result, 'package -pl consumer -am') is result


def test_control_a_skip_tests_run_reports_zero_tests_by_design():
    """CONTROL: `-DskipTests` asks for no test, so an empty population is expected."""
    result = _run_result(
        'maven-zero-tests-executed.log', status='success', exit_code=0, command='mvnw test -DskipTests'
    )

    assert apply_zero_test_guard(result, 'test -DskipTests') is result


def test_control_explicit_skip_false_does_not_disable_the_guard():
    """CONTROL: `-DskipTests=false` asks for the tests, not for a skip."""
    result = _run_result(
        'maven-zero-tests-executed.log', status='success', exit_code=0, command='mvnw test -DskipTests=false'
    )

    guarded = apply_zero_test_guard(result, 'test -DskipTests=false')

    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING)


def test_the_package_ladder_run_with_a_zero_summary_is_not_success():
    """The reactor-test-artifact `package` ladder is a test run too."""
    result = _run_result(
        'maven-zero-tests-executed.log', status='success', exit_code=0, command='mvnw package -pl consumer -am'
    )

    guarded = apply_zero_test_guard(result, 'package -pl consumer -am')

    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING)


def test_control_a_skip_stated_by_the_log_is_not_an_empty_population(tmp_path):
    """CONTROL: a run that SAYS it skipped is a requested skip, not a false green.

    `-DskipTests` set in `.mvn/maven.config` or `MAVEN_OPTS` is invisible on the
    command line this guard is handed, so the log's own skip marker is what keeps
    such a run from being reported as an empty population — provided the log says
    nothing else about the population.
    """
    log_file = tmp_path / 'skipped.log'
    log_file.write_text(
        '[INFO] --- surefire:3.5.2:test (default-test) @ awaits ---\n[INFO] Tests are skipped.\n[INFO] BUILD SUCCESS\n',
        encoding='utf-8',
    )

    result = {
        'status': 'success',
        'exit_code': 0,
        'duration_seconds': 1,
        'log_file': str(log_file),
        'command': 'mvnw test',
    }

    assert apply_zero_test_guard(result, 'test') is result


def test_a_module_tests_package_run_that_says_it_skipped_keeps_its_green(tmp_path):
    """A requested skip is a requested skip on the module-tests `package` form too.

    `-DskipTests` set through `.mvn/maven.config` is invisible in the arguments, so
    the log's own `Tests are skipped.` line is the only evidence that the empty run
    was asked for. The canonical arm consults it before refusing.
    """
    log_file = tmp_path / 'package-skip.log'
    log_file.write_text(
        '[INFO] --- surefire:3.5.2:test (default-test) @ probe ---\n[INFO] Tests are skipped.\n[INFO] BUILD SUCCESS\n',
        encoding='utf-8',
    )
    result = {
        'status': 'success',
        'exit_code': 0,
        'duration_seconds': 1,
        'log_file': str(log_file),
        'command': 'mvnw package',
    }

    guarded = apply_zero_test_guard(result, 'package', project_dir=str(tmp_path), canonical='module-tests')

    assert guarded['status'] == 'success'


def test_cmd_run_forwards_the_canonical_to_the_guard(tmp_path, monkeypatch, capsys):
    """The `cmd_run` hop is pinned: a dropped forward silently disables the guard.

    Every other hop has its own test, and deleting ONE argument at the
    `cmd_run` → in-process call site would leave the whole suite green while the
    guard went inert again — the exact failure the retarget exists to remove.
    """
    monkeypatch.setenv('PLAN_BASE_DIR', str(tmp_path))
    (tmp_path / 'mvnw').write_text('#!/bin/sh\n')

    def _recorder(**kwargs):
        return {
            'status': 'success',
            'exit_code': 0,
            'duration_seconds': 1,
            'log_file': str(_LOG_TEST_DATA / 'maven-test-no-summary.log'),
            'command': './mvnw -l /tmp/maven.log package',
            'wrapper': './mvnw',
        }

    monkeypatch.setattr(_factory, 'execute_direct_base', _recorder)
    args = Namespace(
        command_args='package',
        canonical='module-tests',
        project_dir=str(tmp_path),
        plan_id=_PLAN_ID,
        execution_mode='in_process',
        timeout=None,
        mode='actionable',
        format='toon',
    )

    exit_code = _maven_execute_mod.cmd_run(args)

    # The guard's verdict is the proof the value crossed this hop: without
    # ``canonical=canonical`` at the in-process call site the wrapper sees None
    # and the same run reports success.
    assert exit_code == 0
    assert TEST_RUN_EXECUTED_NOTHING in capsys.readouterr().out


def test_a_skipping_module_does_not_excuse_another_modules_zero_summary(tmp_path):
    """A summary naming zero is evidence, whatever another module's skip line says.

    The marker is consulted only when the log carries no test summary at all, so
    a reactor whose module a skipped and whose module b collected nothing cannot
    report a green on module a's marker.
    """
    log_file = tmp_path / 'skip-and-zero.log'
    log_file.write_text(
        '[INFO] --- surefire:3.5.2:test (default-test) @ a ---\n'
        '[INFO] Tests are skipped.\n'
        '[INFO] --- surefire:3.5.2:test (default-test) @ b ---\n'
        '[INFO] Results:\n'
        '[INFO] Tests run: 0, Failures: 0, Errors: 0, Skipped: 0\n'
        '[INFO] BUILD SUCCESS\n',
        encoding='utf-8',
    )
    result = {
        'status': 'success',
        'exit_code': 0,
        'duration_seconds': 1,
        'log_file': str(log_file),
        'command': 'mvnw test',
    }

    guarded = apply_zero_test_guard(result, 'test')

    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING)


def test_an_unlisted_option_value_does_not_hide_the_goal():
    """A goal is recognised by Maven's vocabulary, not by an option list.

    `-gt` takes a separate value and is not one of the options the canonicals
    emit; the goal after it must still be seen, or an exit-0 run that executed
    nothing would keep its green.
    """
    result = _run_result(
        'maven-test-no-summary.log', status='success', exit_code=0, command='mvnw -gt /opt/toolchains.xml test'
    )

    guarded = apply_zero_test_guard(result, '-gt /opt/toolchains.xml test')

    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING)


def test_a_plugin_goal_form_is_a_test_run_too():
    """`surefire:test` runs the tests, so its zero population is not a green."""
    result = _run_result('maven-zero-tests-executed.log', status='success', exit_code=0, command='mvnw surefire:test')

    guarded = apply_zero_test_guard(result, 'surefire:test')

    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING)


def test_an_option_value_shaped_like_a_goal_is_not_taken_for_one():
    """`-pl` values that look like a goal must not hide the real one.

    `:core` and `integration-test` are both plausible `-pl` values and both are
    spelled like a goal; reading either as the goal would switch the guard off
    for `mvn -pl :core test`.
    """
    result = _run_result('maven-test-no-summary.log', status='success', exit_code=0, command='mvnw test')

    for args in ('-pl :core test', '-pl integration-test test', '-f C:/repo/pom.xml test'):
        guarded = apply_zero_test_guard(result, args)
        assert guarded['status'] == 'indeterminate', args
        assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING), args


def test_control_a_module_named_like_a_phase_behind_pl_is_not_the_goal():
    """CONTROL: `mvn -pl test verify` is a VERIFY run, not a test run."""
    result = _run_result('maven-test-no-summary.log', status='success', exit_code=0, command='mvnw verify')

    assert apply_zero_test_guard(result, '-pl test verify') is result


# =============================================================================
# Drift guards: the two vocabularies this module reads must stay in step
# =============================================================================


def test_the_failure_and_advisory_category_sets_cover_the_parser_vocabulary():
    """Every category the parser can emit is classified here, and only once.

    A category added to `MAVEN_PATTERNS` later would otherwise fall outside both
    sets and be treated as advisory by the back-off — silently turning a real
    failure into a relabel.
    """
    failure = _maven_execute_mod._FAILURE_ISSUE_CATEGORIES
    advisory = _maven_execute_mod._ADVISORY_ISSUE_CATEGORIES
    declared = set(_maven_cmd_parse_mod.MAVEN_PATTERNS)

    assert not failure & advisory
    assert declared <= failure | advisory
    assert 'other' not in failure | advisory, "'other' is the uncategorised default, classified by severity"


def test_every_built_module_tests_canonical_leads_with_a_recognised_test_goal():
    """The zero-test guard's goal set must cover what discovery emits.

    Both module-tests shapes — the plain `test` ladder and the `package` ladder of
    a reactor-test-artifact consumer — are read back out of the builder's own
    output, so a new shape there fails here instead of slipping past the guard.
    """
    test_phase_goal = _maven_execute_mod._test_phase_goal
    shared = {
        'module_name': 'probe',
        'has_sources': True,
        'has_tests': True,
        'profiles': [],
        'relative_path': 'probe',
    }
    plain = _maven_discover_mod._build_commands(packaging='jar', **shared)
    ladder = _maven_discover_mod._build_commands(packaging='jar', consumes_reactor_test_artifact=True, **shared)

    for commands in (plain, ladder):
        executable = commands['module-tests']
        args = executable.split('--command-args "', 1)[1].rstrip('"')
        assert test_phase_goal(args) is not None, args


def test_leading_goal_is_read_past_the_boolean_lax_checksums_flag():
    """`mvn -c test` is a test run: `-c` is boolean, so `test` is the goal."""
    result = _run_result('maven-test-no-summary.log', status='success', exit_code=0, command='mvnw -c test')

    guarded = apply_zero_test_guard(result, '-c test')

    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING)


def test_leading_goal_is_read_past_a_value_taking_option():
    """`mvn -pl core test` is a test run: the option's value is not the goal."""
    result = _run_result('maven-test-no-summary.log', status='success', exit_code=0, command='mvnw -pl core test')

    guarded = apply_zero_test_guard(result, '-pl core test')

    assert guarded['status'] == 'indeterminate'
    assert guarded['message'].startswith(TEST_RUN_EXECUTED_NOTHING)


def test_an_error_level_advisory_beside_a_miss_keeps_the_failure(tmp_path):
    """An `[ERROR]`-level javadoc failure is a real failure, not an advisory.

    The `javadoc` pattern files such a line under `javadoc_warning`, and a
    category-only back-off would drop it when another module reports a miss.
    Severity decides: an `[ERROR]` line is the build failure whatever its
    category.
    """
    log_file = tmp_path / 'miss-and-javadoc.log'
    log_file.write_text(
        '[ERROR] Failed to execute goal org.apache.maven.plugins:maven-surefire-plugin:3.5.2:test '
        '(default-test) on project b: No tests matching pattern "Awaits#runs" were executed!\n'
        '[ERROR] Failed to execute goal org.apache.maven.plugins:maven-javadoc-plugin:3.11.2:jar '
        '(attach-javadocs) on project a: Javadoc generation failed.\n'
        '[INFO] BUILD FAILURE\n',
        encoding='utf-8',
    )
    result = {
        'status': 'error',
        'exit_code': 1,
        'duration_seconds': 4,
        'log_file': str(log_file),
        'command': _SELECTOR_COMMAND,
    }

    assert apply_selector_miss_guard(result) is result


def test_unmeasured_summary_does_not_claim_the_run_executed_nothing(tmp_path):
    """An unmeasured summary cannot answer how much ran, so nothing is claimed."""
    log_file = tmp_path / 'miss-and-unmeasured.log'
    log_file.write_text(
        '[INFO] No tests matching pattern "Awaits#runs" were executed!\n'
        '[ERROR] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0\n'
        '[INFO] BUILD SUCCESS\n',
        encoding='utf-8',
    )
    result = {
        'status': 'success',
        'exit_code': 0,
        'duration_seconds': 4,
        'log_file': str(log_file),
        'command': _SELECTOR_COMMAND,
    }

    guarded = apply_selector_miss_guard(result)

    assert guarded['status'] == 'indeterminate'
    assert 'executed nothing' not in guarded['message'], guarded['message']
    assert 'does not measure' in guarded['message'], guarded['message']


def test_control_a_suppressed_partial_reactor_miss_is_the_documented_limit(tmp_path):
    """CONTROL (recorded limit): an undetectable suppressed miss stays green.

    With `-Dsurefire.failIfNoSpecifiedTests=false`, a module whose scan is empty
    prints nothing and another module's summary keeps the aggregate positive, so
    the log carries no signal that a selector was applied at all. The run is green
    by design here; `build-maven/SKILL.md` § "Test selectors" states the limit.
    """
    log_file = tmp_path / 'suppressed-partial-miss.log'
    log_file.write_text(
        '[INFO] --- surefire:3.5.2:test (default-test) @ a ---\n'
        '[INFO] Results:\n'
        '[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0\n'
        '[INFO] --- surefire:3.5.2:test (default-test) @ b ---\n'
        '[INFO] BUILD SUCCESS\n',
        encoding='utf-8',
    )
    result = {
        'status': 'success',
        'exit_code': 0,
        'duration_seconds': 3,
        'log_file': str(log_file),
        'command': 'mvnw test',
    }

    assert apply_selector_miss_guard(result) is result
    assert apply_zero_test_guard(result, 'test') is result


def test_execute_direct_is_wired_to_the_zero_test_guard(tmp_path, monkeypatch):
    """The zero-test guard is REACHED by the executor, not merely available beside it."""
    monkeypatch.setenv('PLAN_BASE_DIR', str(tmp_path))
    (tmp_path / 'mvnw').write_text('#!/bin/sh\n')

    def _recorder(**kwargs):
        return {
            'status': 'success',
            'exit_code': 0,
            'duration_seconds': 1,
            'log_file': str(_LOG_TEST_DATA / 'maven-test-no-summary.log'),
            'command': './mvnw -l /tmp/maven.log test',
            'wrapper': './mvnw',
        }

    monkeypatch.setattr(_factory, 'execute_direct_base', _recorder)

    result = execute_direct(args='test', command_key='maven:test', project_dir=str(tmp_path), plan_id=_PLAN_ID)

    assert result['status'] == 'indeterminate'
    assert TEST_RUN_EXECUTED_NOTHING in result['message']
    assert result['wrapper'] == './mvnw'


def test_a_module_tests_package_run_that_executed_nothing_is_indeterminate(tmp_path, monkeypatch):
    """The `package` form of the module-tests canonical is held to "something executed".

    A reactor root whose ladder leads with `package` exits 0 having run no test at
    all when the profile the canonical counted is not the one Maven selects
    (issue #2000). What separates that run from a compile-and-package run is the
    CANONICAL the caller named, and that arrives on the `--canonical` channel the
    wrapper receives — never on the argument string, which cannot tell the two
    apart.
    """
    monkeypatch.setenv('PLAN_BASE_DIR', str(tmp_path))
    (tmp_path / 'mvnw').write_text('#!/bin/sh\n')

    def _recorder(**kwargs):
        return {
            'status': 'success',
            'exit_code': 0,
            'duration_seconds': 1,
            'log_file': str(_LOG_TEST_DATA / 'maven-test-no-summary.log'),
            'command': './mvnw -l /tmp/maven.log package -pl consumer -am',
            'wrapper': './mvnw',
        }

    monkeypatch.setattr(_factory, 'execute_direct_base', _recorder)

    result = execute_direct(
        args='package -pl consumer -am',
        command_key='maven:package_-pl_consumer_-am',
        project_dir=str(tmp_path),
        plan_id=_PLAN_ID,
        canonical='module-tests',
    )

    assert result['status'] == 'indeterminate'
    assert TEST_RUN_EXECUTED_NOTHING in result['message']


def test_the_same_package_args_without_the_canonical_stay_green(tmp_path, monkeypatch):
    """CONTROL: the SAME argv, dispatched as no canonical, keeps its green.

    This is the case the identity exists for: `package -pl consumer -am` is what
    the module-tests ladder emits AND what a plain package invocation carries, so
    only the declared canonical can separate them.
    """
    monkeypatch.setenv('PLAN_BASE_DIR', str(tmp_path))
    (tmp_path / 'mvnw').write_text('#!/bin/sh\n')

    def _recorder(**kwargs):
        return {
            'status': 'success',
            'exit_code': 0,
            'duration_seconds': 1,
            'log_file': str(_LOG_TEST_DATA / 'maven-test-no-summary.log'),
            'command': './mvnw -l /tmp/maven.log package -pl consumer -am',
            'wrapper': './mvnw',
        }

    monkeypatch.setattr(_factory, 'execute_direct_base', _recorder)

    result = execute_direct(
        args='package -pl consumer -am',
        command_key='maven:package_-pl_consumer_-am',
        project_dir=str(tmp_path),
        plan_id=_PLAN_ID,
    )

    assert result['status'] == 'success'


def test_a_module_tests_package_run_with_a_summary_stays_green(tmp_path):
    """CONTROL: the guard is not a blanket refusal of the `package` form.

    A module-tests `package` run whose measured summary reports executed tests
    credits the gate exactly as before.
    """
    result = _run_result(
        'maven-success-real.log', status='success', exit_code=0, command='mvnw package -pl consumer -am'
    )

    guarded = apply_zero_test_guard(
        result,
        'package -pl consumer -am',
        project_dir=str(tmp_path),
        canonical='module-tests',
    )

    assert guarded['status'] == 'success'


def test_a_module_tests_package_run_with_a_fresh_report_stays_green(tmp_path):
    """CONTROL: a hidden summary is not an empty population, on the package form too."""
    result = _quiet_guard_result(tmp_path, 'maven-test-no-summary.log')
    _write_surefire_report(tmp_path, 5)

    guarded = apply_zero_test_guard(
        result,
        'package -pl consumer -am',
        project_dir=str(tmp_path),
        canonical='module-tests',
    )

    assert guarded['status'] == 'success'


@pytest.mark.parametrize('canonical', ['package', 'quality-gate', 'verify', 'module-tests-reactive'])
def test_a_package_run_outside_the_module_tests_canonical_keeps_its_green(tmp_path, canonical):
    """CONTROL: only the exact module-tests canonical is held; a lookalike name is not.

    The arguments are identical in every case — the same `package` invocation the
    module-tests ladder emits — so the CANONICAL is the only fact that could
    separate them. `module-tests-reactive` pins the exact-name comparison: a
    canonical that merely shares a prefix is a different canonical.
    """
    result = _quiet_guard_result(tmp_path, 'maven-test-no-summary.log')

    guarded = apply_zero_test_guard(
        result,
        'package -pl consumer -am',
        project_dir=str(tmp_path),
        canonical=canonical,
    )

    assert guarded['status'] == 'success'


# =============================================================================
# "Collected nothing" vs "the summary was not visible"
# =============================================================================


def _quiet_guard_result(tmp_path: Path, fixture_name: str) -> dict:
    """A green test-phase result whose log reproduces a fixture, copied so its age is ours."""
    log_text = (_LOG_TEST_DATA / fixture_name).read_text(encoding='utf-8')
    log_file = tmp_path / fixture_name
    log_file.write_text(log_text, encoding='utf-8')
    return {
        'status': 'success',
        'exit_code': 0,
        'duration_seconds': 4,
        'log_file': str(log_file),
        'command': 'mvnw test',
    }


def _write_surefire_report(root: Path, tests: int, *, skipped: int = 0, module: str = '') -> Path:
    """Write one Surefire per-class XML report, as a real run leaves behind.

    ``skipped`` states how many of the ``tests`` the run collected were skipped
    rather than executed; a fully skipped class is what a green zero-execution run
    leaves on disk.
    """
    report_dir = root / module / 'target' / 'surefire-reports'
    report_dir.mkdir(parents=True, exist_ok=True)
    report = report_dir / 'TEST-com.example.SampleTest.xml'
    report.write_text(
        f'<testsuite name="com.example.SampleTest" tests="{tests}" failures="0" errors="0" skipped="{skipped}"/>\n',
        encoding='utf-8',
    )
    return report


def test_a_quiet_run_whose_report_shows_executed_tests_keeps_its_green(tmp_path):
    """A hidden summary is not an empty population (Maven 3.9.16, Surefire 3.5.2).

    ``-q`` supplied through ``.mvn/maven.config`` or ``MAVEN_OPTS`` — and
    Surefire's ``printSummary=false`` — hide the summary LINE, not the per-class
    report the plugin writes. Reading that report is what tells this run apart
    from one that collected nothing.
    """
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')
    _write_surefire_report(tmp_path, 7)

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'success'


def test_a_report_from_a_reactor_module_is_read_too(tmp_path):
    """The report lives in the MODULE that ran the tests, not necessarily the root."""
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')
    _write_surefire_report(tmp_path, 3, module='core-api')

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'success'


def test_control_a_report_older_than_the_run_does_not_credit_it(tmp_path):
    """CONTROL: a previous run's report cannot stand in for this one.

    Crediting a stale ``TEST-*.xml`` would turn "executed nothing" into a green —
    the exact false credit this guard exists to remove — so a report written
    before this run's log is ignored.
    """
    report = _write_surefire_report(tmp_path, 7)
    os.utime(report, (1, 1))
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'indeterminate'
    assert TEST_RUN_EXECUTED_NOTHING in guarded['message']


def test_a_report_with_no_executed_test_does_not_credit_the_run(tmp_path):
    """CONTROL: a report that collected zero names no executed test."""
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')
    _write_surefire_report(tmp_path, 0)

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'indeterminate'


def test_a_report_whose_whole_population_was_skipped_does_not_credit_the_run(tmp_path):
    """The credit counts EXECUTED tests, so a fully skipped class credits nothing.

    ``tests`` counts every collected test, skipped ones included, and a green run
    that skipped its whole population executed none of it. Crediting that would
    let a ``@Disabled``-only class or a selector that skips everything certify a
    tree whose tests never ran.
    """
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')
    _write_surefire_report(tmp_path, 3, skipped=3)

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'indeterminate'
    assert TEST_RUN_EXECUTED_NOTHING in guarded['message']


def test_a_report_with_a_negative_count_credits_nothing(tmp_path):
    """A negative count is impossible, so it is no evidence either.

    ``skipped="-1"`` beside ``tests="0"`` would otherwise compute one executed
    test out of a report that collected none.
    """
    report_dir = tmp_path / 'target' / 'surefire-reports'
    report_dir.mkdir(parents=True)
    (report_dir / 'TEST-com.example.SampleTest.xml').write_text(
        '<testsuite name="com.example.SampleTest" tests="0" failures="0" errors="0" skipped="-1"/>\n',
        encoding='utf-8',
    )
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'indeterminate'
    assert TEST_RUN_EXECUTED_NOTHING in guarded['message']


def test_a_measured_summary_that_skipped_its_whole_population_is_not_a_green():
    """The summary path counts executed tests too, not only the report credit.

    ``Tests run: 3, Failures: 0, Errors: 0, Skipped: 3`` is a visible summary of
    three collected tests and zero executed ones. Reading its COLLECTED total as
    evidence credited a green run that ran nothing.
    """
    result = _run_result('maven-all-skipped-summary.log', status='success', exit_code=0, command='mvnw test')

    guarded = apply_zero_test_guard(result, 'test')

    assert guarded['status'] == 'indeterminate'
    assert TEST_RUN_EXECUTED_NOTHING in guarded['message']


def test_control_a_measured_summary_with_executed_tests_keeps_its_green():
    """MATCHED CONTROL: a measured summary with executed tests stays green."""
    result = _run_result('maven-success-real.log', status='success', exit_code=0, command='mvnw test')

    guarded = apply_zero_test_guard(result, 'test')

    assert guarded['status'] == 'success'


def test_control_a_report_with_executed_tests_still_credits_the_run(tmp_path):
    """MATCHED CONTROL: the same report shape with nothing skipped still credits."""
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')
    _write_surefire_report(tmp_path, 3, skipped=0)

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'success'


def test_a_report_without_a_skipped_count_credits_nothing(tmp_path):
    """An unstated skip count is not zero skips — the report must STATE both counts.

    A ``TEST-*.xml`` that names ``tests`` but omits ``skipped`` (or carries a
    non-integer there) cannot show that any test executed, and reading the absence
    as zero would credit the run on a count the report never gave.
    """
    report_dir = tmp_path / 'target' / 'surefire-reports'
    report_dir.mkdir(parents=True)
    (report_dir / 'TEST-com.example.SampleTest.xml').write_text(
        '<testsuite name="com.example.SampleTest" tests="3" failures="0" errors="0"/>\n',
        encoding='utf-8',
    )
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'indeterminate'
    assert TEST_RUN_EXECUTED_NOTHING in guarded['message']


def test_a_module_with_no_test_class_keeps_its_green(tmp_path):
    """Surefire matched no test class, so the green is truthful (Maven 3.9.16, Surefire 3.5.2).

    A module whose ``src/test/java`` holds only helpers prints this and writes no
    report: the plugin RAN and said there was nothing to run. Only a run that
    measured ``Tests run: 0`` is evidence of an empty selected population, and
    that branch is checked first.
    """
    result = _quiet_guard_result(tmp_path, 'maven-no-test-class.log')

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'success'


def test_control_a_measured_zero_beside_the_no_tests_marker_stays_indeterminate():
    """CONTROL: a MEASURED zero outranks the marker — it is evidence, the marker is not.

    ``maven-zero-tests-executed.log`` carries both ``No tests to run.`` and a
    ``Tests run: 0`` summary. The measured zero is the stronger fact and keeps the
    run indeterminate.
    """
    result = _run_result('maven-zero-tests-executed.log', status='success', exit_code=0, command='mvnw test')

    guarded = apply_zero_test_guard(result, 'test')

    assert guarded['status'] == 'indeterminate'


def test_without_a_project_dir_a_summary_less_run_stays_indeterminate(tmp_path):
    """A caller that names no directory gets no report credit — the fail-closed default."""
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')
    _write_surefire_report(tmp_path, 7)

    guarded = apply_zero_test_guard(result, 'test')

    assert guarded['status'] == 'indeterminate'


# =============================================================================
# The guard's false negatives
# =============================================================================


def test_a_skip_phrase_inside_test_output_does_not_silence_the_guard(tmp_path):
    """Only Maven's OWN line is the skip marker, not the same words inside output.

    A test that prints "Tests are skipped." must not satisfy the marker: a
    substring match over the whole log turns a run that summarised nothing into a
    green.
    """
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')
    log = Path(result['log_file'])
    log.write_text(
        '[INFO] --- surefire:3.5.2:test (default-test) @ a ---\n'
        '[INFO] com.example.OutputTest: Tests are skipped. (this is test stdout)\n'
        '[INFO] BUILD SUCCESS\n',
        encoding='utf-8',
    )

    guarded = apply_zero_test_guard(result, 'test')

    assert guarded['status'] == 'indeterminate'


def test_a_report_written_before_the_log_finished_still_counts(tmp_path):
    """The bound is the run's START, not the log's last write (Maven 3.9.16, Surefire 3.5.2).

    A real run writes its Surefire reports mid-build and keeps appending to the
    log afterwards (``BUILD SUCCESS``, the reactor summary), so a report is
    normally OLDER than the log's final stamp. Bounding on the start keeps it;
    bounding on the log's last write would discard every real report.
    """
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')
    _write_surefire_report(tmp_path, 7)
    log_file = Path(result['log_file'])
    log_file.write_text(log_file.read_text(encoding='utf-8') + '[INFO] BUILD SUCCESS\n', encoding='utf-8')

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'success'


def test_a_no_tests_phrase_inside_test_output_does_not_earn_a_green(tmp_path):
    """Only Surefire's OWN line is the no-test-class answer, not the same words inside output."""
    result = _quiet_guard_result(tmp_path, 'maven-quiet-green-no-summary.log')
    Path(result['log_file']).write_text(
        '[INFO] --- surefire:3.5.2:test (default-test) @ a ---\n'
        '[INFO] com.example.OutputTest: No tests to run. (this is test stdout)\n'
        '[INFO] BUILD SUCCESS\n',
        encoding='utf-8',
    )

    guarded = apply_zero_test_guard(result, 'test', project_dir=str(tmp_path))

    assert guarded['status'] == 'indeterminate'


def test_a_fully_qualified_plugin_goal_is_a_test_phase_goal():
    """``g:a:v:test`` is a goal Maven accepts, so the guard must read it.

    A two-part pattern cannot see the version segment, so the run stays unguarded.
    """
    goal = 'org.apache.maven.plugins:maven-surefire-plugin:3.5.2:test'

    assert _maven_execute_mod._test_phase_goal(goal) == goal


def test_a_fully_qualified_test_goal_run_is_guarded():
    """A summary-less run of a fully-qualified goal is not a green."""
    result = _run_result(
        'maven-test-no-summary.log',
        status='success',
        exit_code=0,
        command='mvnw org.apache.maven.plugins:maven-surefire-plugin:3.5.2:test',
    )

    guarded = apply_zero_test_guard(result, 'org.apache.maven.plugins:maven-surefire-plugin:3.5.2:test')

    assert guarded['status'] == 'indeterminate'


def test_a_failsafe_integration_selector_is_read():
    """``-Dit.test`` is the Failsafe selector, and the same wrong-selection shape."""
    assert _maven_cmd_parse_mod.dtest_selector('mvnw verify -Dit.test=Awaits#runs') == 'Awaits#runs'
    assert _maven_cmd_parse_mod.dtest_selector('mvnw test -Dtest=Awaits#runs') == 'Awaits#runs'


def test_a_named_failsafe_miss_on_a_verify_run_is_not_a_green(tmp_path):
    """A ``verify`` run whose Failsafe selector matched nothing is not green.

    The runner names the pattern on its FAILURE path, which is the shape a
    ``-Dit.test`` miss takes under the default ``failIfNoSpecifiedTests``. Reading
    only ``-Dtest`` leaves the whole integration-test selector unguarded, so this
    run reads as its own bare failure rather than as the named wrong selection.
    """
    log_file = tmp_path / 'failsafe-miss.log'
    log_file.write_text(
        '[INFO] --- failsafe:3.5.2:integration-test (default) @ a ---\n'
        '[ERROR] Failed to execute goal org.apache.maven.plugins:maven-failsafe-plugin:3.5.2:integration-test '
        '(default) on project a: No tests matching pattern "Awaits#runs" were executed! '
        '(Set -Dfailsafe.failIfNoSpecifiedTests=false to ignore this error.)\n'
        '[INFO] BUILD FAILURE\n',
        encoding='utf-8',
    )
    result = {
        'status': 'error',
        'exit_code': 1,
        'duration_seconds': 3,
        'log_file': str(log_file),
        'command': 'mvnw verify -Dit.test=Awaits#runs',
    }

    guarded = apply_selector_miss_guard(result)

    assert guarded['status'] == 'indeterminate'
    assert TEST_SELECTOR_MATCHED_NOTHING in guarded['message']


def test_the_build_skill_records_the_daemon_and_selector_limits():
    """The two limits are stated once, where a reader of a non-firing guard looks."""
    from conftest import MARKETPLACE_ROOT

    text = (MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'build-maven' / 'SKILL.md').read_text(encoding='utf-8')

    assert 'A daemon not reconciled to the current code does not run these guards.' in text
    assert '`-Dit.test`' in text
