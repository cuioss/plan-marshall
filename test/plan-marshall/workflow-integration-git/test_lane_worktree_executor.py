#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""PLAN-LB-92 D1/D2: a lane worktree carries its own executor.

D1 — ``worktree-create`` PRODUCES ``{worktree}/.plan/execute-script.py`` through
the seam the lifecycle's phase-5 move-in already uses
(``prepare_execute._generate_worktree_executor``: generate with
``--marketplace-root {worktree}`` and ``cwd`` pinned to the worktree, then the
copy-from-main fallback), non-fatally and idempotently, with the verdict taken
from the file on disk. The payload states ``executor_in_worktree`` and, when the
verdict is ``absent``, the reason it got there.

D2 — ``worktree-executor-refresh`` re-runs the same seam on demand, so a plan
that adds, removes or renames a script verb can resolve its own new notation
from its own worktree without a direct interpreter call to the generator.

The two fixtures are deliberately different:

* ``main_repo`` stages a real-git checkout whose ``marketplace/`` is ABSENT —
  the consumer-project shape — so both D1 mechanisms can be driven in isolation
  (generation stubbed, real copy fallback; and the reverse).
* ``generated_repo`` stages a real-git checkout whose ``marketplace/`` holds one
  bundle script and runs the REAL generator end-to-end, which is the only way to
  observe the D2 claim that a branch-added script resolves only after the verb.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import pytest

from conftest import MARKETPLACE_ROOT, load_script_module, parse_ns

_GIT_WF = ('plan-marshall', 'workflow-integration-git', 'git-workflow.py')

git_workflow = load_script_module(*_GIT_WF)

_PLAN_ID = 'lb-92-lane-worktree-executor'

_MAIN_EXECUTOR_BODY = '#!/usr/bin/env python3\n# the main checkout executor\n'
_CREATION_MARKER = '#!/usr/bin/env python3\n# produced at worktree creation\n'
_MOVE_IN_MARKER = '#!/usr/bin/env python3\n# produced at phase-5 move-in\n'

#: A stand-in bundle script. ``argparse`` is what makes ``--help`` meaningful to
#: the generated executor, so the smoke call below proves dispatch rather than
#: merely proving the file was written. Subparsers are declared so the
#: GENERATED SURFACE has real verbs to validate against — that surface is what a
#: branch-added verb must go through.
_VERB_SCRIPT_RELATIVE = Path('marketplace/bundles/plan-marshall/skills/demo/scripts/alpha.py')
_VERB_SCRIPT_TEMPLATE = (
    'import argparse\n'
    '\n'
    'parser = argparse.ArgumentParser(allow_abbrev=False)\n'
    "sub = parser.add_subparsers(dest='verb')\n"
    '{subparsers}'
    'parser.parse_args()\n'
)

#: A stand-in bundle script with no subcommands, for the added-script case.
_SCRIPT_BODY = (
    'import argparse\n'
    '\n'
    "parser = argparse.ArgumentParser(description='{label}', allow_abbrev=False)\n"
    'parser.parse_args()\n'
)


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture(autouse=True)
def _scrub_git_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear inherited git location variables for the whole module.

    ``_init_repo`` runs ``git init`` / ``config`` / ``add`` / ``commit`` against a
    temporary repository. Git resolves those from ``GIT_DIR`` and reads the index
    from ``GIT_INDEX_FILE``, so an inherited value — a hook exporting one is the
    realistic case — would point the fixture's commands at the caller's
    repository. Clearing them before every test also covers the child processes
    the tests start, which inherit this environment.
    """
    for name in (
        'GIT_DIR',
        'GIT_WORK_TREE',
        'GIT_COMMON_DIR',
        'GIT_INDEX_FILE',
        'GIT_OBJECT_DIRECTORY',
        'GIT_ALTERNATE_OBJECT_DIRECTORIES',
        'GIT_PREFIX',
    ):
        monkeypatch.delenv(name, raising=False)


def _init_repo(repo: Path) -> None:
    """A real-git checkout with the canonical ``.plan`` layout, no marketplace."""
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(repo)], check=True)
    subprocess.run(['git', '-C', str(repo), 'config', 'user.email', 't@t.test'], check=True)
    subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Test'], check=True)
    (repo / 'README.md').write_text('x\n')
    plan_dir = repo / '.plan'
    plan_dir.mkdir()
    (plan_dir / 'marshal.json').write_text('{"system": {}, "plan": {}}\n')
    (repo / '.gitignore').write_text('.plan/local\n.plan/execute-script.py\n.plan/local/worktrees/\n')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-m', 'init'], check=True)

    # Gitignored runtime state on main: the plan record the move-in needs and
    # main's own executor (the fallback's byte-source).
    (plan_dir / 'local' / 'plans' / _PLAN_ID).mkdir(parents=True)
    (plan_dir / 'local' / 'plans' / _PLAN_ID / 'status.json').write_text('{"phase": "3-planning"}\n')
    (plan_dir / 'execute-script.py').write_text(_MAIN_EXECUTOR_BODY)


def _anchor(main: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Anchor every cwd-relative resolver at the staged checkout.

    ``PLAN_BASE_DIR`` is REMOVED rather than pointed at the fixture: the
    generator writes its output beside the ``.plan`` that resolver names, so an
    ambient override would make a worktree generation land in the harness's
    sandbox instead of the worktree — a test-only shape production never has.
    With it gone the uniform cwd walk applies, exactly as in production, and the
    staged checkout's own ``.plan/local`` is what resolves.
    """
    monkeypatch.chdir(main)
    monkeypatch.delenv('PLAN_BASE_DIR', raising=False)
    import file_ops

    monkeypatch.setattr(file_ops, '_BASE_DIR_OVERRIDE', None)


@pytest.fixture
def main_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    main = tmp_path / 'main'
    main.mkdir()
    _init_repo(main)
    _anchor(main, monkeypatch)
    return main


@pytest.fixture
def generated_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real-git checkout owning one bundle script, so the real generator runs.

    main's executor is deliberately ABSENT: the copy-from-main fallback must not
    be able to satisfy the test, so a ``present`` verdict here can only come from
    a real generation against the worktree's own bundle tree.
    """
    main = tmp_path / 'main'
    main.mkdir()
    _init_repo(main)
    (main / '.plan' / 'execute-script.py').unlink()
    _seed_logging_module(main)
    _write_verb_script(main / _VERB_SCRIPT_RELATIVE, ['old'])
    subprocess.run(['git', '-C', str(main), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(main), 'commit', '-q', '-m', 'add alpha'], check=True)
    _anchor(main, monkeypatch)
    return main


# =============================================================================
# Helpers
# =============================================================================


def _write_verb_script(path: Path, verbs: list[str]) -> Path:
    """Rewrite a script's declared verbs, as a branch changing the surface does."""
    path.parent.mkdir(parents=True, exist_ok=True)
    subparsers = ''.join(f"sub.add_parser('{verb}')\n" for verb in verbs)
    path.write_text(_VERB_SCRIPT_TEMPLATE.format(subparsers=subparsers), encoding='utf-8')
    return path


def _seed_demo_script(tree: Path, name: str, label: str) -> Path:
    """Write one stand-in bundle script into ``tree``'s marketplace."""
    scripts = tree / 'marketplace' / 'bundles' / 'plan-marshall' / 'skills' / 'demo' / 'scripts'
    scripts.mkdir(parents=True, exist_ok=True)
    script = scripts / f'{name}.py'
    script.write_text(_SCRIPT_BODY.format(label=label), encoding='utf-8')
    return script


def _seed_nested_demo_script(worktree: Path, name: str, label: str) -> Path:
    """Write a stand-in demo script under a nested ``scripts/extra/`` directory.

    Its notation is ``plan-marshall:demo:{name}`` while its file lives at
    ``scripts/extra/{name}.py``, so an executor whose embedded map does not carry
    the notation probes the flat ``scripts/{name}.py`` path in its tree-walking
    legs and misses it: only the map rebuilt by ``worktree-executor-refresh``
    resolves the notation.
    """
    scripts = worktree / 'marketplace' / 'bundles' / 'plan-marshall' / 'skills' / 'demo' / 'scripts' / 'extra'
    scripts.mkdir(parents=True, exist_ok=True)
    script = scripts / f'{name}.py'
    script.write_text(_SCRIPT_BODY.format(label=label), encoding='utf-8')
    return script


_INVENTORY_STUB_RELATIVE = Path(
    'marketplace/bundles/pm-plugin-development/skills/tools-marketplace-inventory/scripts/scan-marketplace-inventory.py'
)

_INVENTORY_STUB_BODY = """\
import json
import sys
from pathlib import Path

args = sys.argv[1:]
base = Path(args[args.index('--base-path') + 1])
skills_dir = base / 'plan-marshall' / 'skills'
rows = []
if skills_dir.is_dir():
    for path in sorted(skills_dir.rglob('scripts/**/*.py')):
        if path.name.startswith('_') or path.stem.startswith('test_') or path.stem.endswith('_test'):
            continue
        directory = path.parent
        while directory.name != 'scripts':
            directory = directory.parent
        skill = directory.parent.name
        rows.append(
            {
                'name': path.stem,
                'skill': skill,
                'notation': f'plan-marshall:{skill}:{path.stem}',
                'type': 'python',
                'path_formats': {'absolute': str(path.resolve())},
            }
        )
print(json.dumps({'status': 'success', 'bundles': {'plan-marshall': {'scripts': rows}}}))
"""


def _seed_inventory_stub(main: Path) -> None:
    """Give the fixture tree the real inventory entry point and bundle identity.

    Without the scanner the generator falls back to flat glob discovery and sees
    no nested scripts; the stub scans ``plan-marshall/skills/**/scripts/**``
    recursively like the real inventory does. The bundle identity file makes the
    coverage verdict enumerate that same tree.
    """
    plugin = main / 'marketplace' / 'bundles' / 'plan-marshall' / '.claude-plugin' / 'plugin.json'
    plugin.parent.mkdir(parents=True, exist_ok=True)
    plugin.write_text('{"name": "plan-marshall"}\n', encoding='utf-8')
    script = main / _INVENTORY_STUB_RELATIVE
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(_INVENTORY_STUB_BODY, encoding='utf-8')
    subprocess.run(['git', '-C', str(main), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(main), 'commit', '-q', '-m', 'seed inventory stub'], check=True)


def _seed_logging_module(tree: Path) -> None:
    """Seed the module the generated executor's own header imports.

    ``generate_executor`` refuses a base whose ``manage-logging/scripts``
    directory is absent (``logging_module_dir_missing``), and the header it
    emits imports its names from ``plan_logging``. The names are read from the
    executor template so a newly imported helper cannot leave this stand-in
    unable to start. A fixture marketplace without that directory — or with a
    module missing one of the names — can never produce a runnable executor,
    whatever else it holds.
    """
    scripts = tree / 'marketplace' / 'bundles' / 'plan-marshall' / 'skills' / 'manage-logging' / 'scripts'
    scripts.mkdir(parents=True, exist_ok=True)
    template = (
        MARKETPLACE_ROOT
        / 'plan-marshall'
        / 'skills'
        / 'tools-script-executor'
        / 'templates'
        / 'execute-script.py.template'
    ).read_text(encoding='utf-8')
    block = re.search(r'from plan_logging import \((.*?)\)', template, re.DOTALL)
    names = re.findall(r'^\s*([a-z_][a-z0-9_]*)\s*,', block.group(1), re.MULTILINE) if block is not None else []
    assert names
    body = '"""Stand-in for the names the generated executor header imports."""\n\n'
    body += ''.join(f'def {name}(*_args, **_kwargs):\n    return None\n\n' for name in names)
    (scripts / 'plan_logging.py').write_text(body, encoding='utf-8')


def _create_worktree() -> dict:
    """Run ``worktree-create`` through that script's OWN parser."""
    ns = parse_ns(*_GIT_WF, 'worktree-create', '--plan-id', _PLAN_ID, '--branch', f'fix/{_PLAN_ID}')
    return dict(git_workflow.cmd_worktree_create(ns))


def _prepare_ns() -> Namespace:
    ns: Namespace = parse_ns(
        'plan-marshall',
        'workflow-integration-git',
        'prepare_execute.py',
        'prepare',
        '--plan-id',
        _PLAN_ID,
        '--branch',
        f'fix/{_PLAN_ID}',
    )
    return ns


def _live_prepare_execute():
    """Return the ``prepare_execute`` module the production code will import.

    Several suites in this tree load ``prepare_execute.py`` through
    ``load_script_module`` under its DEFAULT module name, and every such load
    REPLACES the ``sys.modules`` entry — so the object this file bound at import
    time can already be a displaced copy by the time a test runs. A patch has to
    land on the copy production resolves, which is the one published under the
    module's own name at call time.
    """
    import importlib

    return sys.modules.get('prepare_execute') or importlib.import_module('prepare_execute')


def _worktree_executor(worktree: Path) -> Path:
    return worktree / '.plan' / 'execute-script.py'


def _stub_generation(monkeypatch: pytest.MonkeyPatch, body: str | None) -> list[str]:
    """Replace the shared production seam with a deterministic outcome.

    ``body`` writes a marker file (generation succeeded); ``None`` reports the
    failure shape the real seam produces when generation cannot land a file, so
    each test isolates ONE mechanism and the copy-from-main fallback stays REAL
    in every call.
    """
    calls: list[str] = []

    def fake_generate(
        worktree_path: Path, plan_id: str, *, allow_copy: bool = True, detached: bool = False
    ) -> tuple[bool, str, str | None]:
        calls.append(plan_id)
        if body is None:
            return False, 'generation exited 1: no marketplace tree in this fixture', None
        target = _worktree_executor(worktree_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding='utf-8')
        return True, f'worktree executor generated at {target}', 'marketplace_generation'

    monkeypatch.setattr(_live_prepare_execute(), '_generate_worktree_executor', fake_generate)
    return calls


def _run_executor(executor: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Dispatch ``args`` through an executor, as a caller would.

    The generated header imports shared modules (`plan_logging`, `toon_parser`,
    `_ledger_core`, `file_ops`, …) from sibling SKILLS, transitively. The fixture
    marketplace carries only the demo scripts, so every real skill's scripts
    directory is supplied on ``PYTHONPATH`` — which is what a real checkout
    supplies on disk. Without it the fixture would have to re-create the whole
    shared-module set, and the test would pass only where the ambient environment
    happened to provide it.
    """
    from conftest import PROJECT_ROOT

    shared = sorted({str(path) for path in (PROJECT_ROOT / 'marketplace' / 'bundles').glob('*/skills/*/scripts')})
    env = dict(os.environ)
    inherited = env.get('PYTHONPATH', '')
    env['PYTHONPATH'] = os.pathsep.join([*shared, inherited] if inherited else shared)
    return subprocess.run(
        [sys.executable, str(executor), *args],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        env=env,
    )


# =============================================================================
# D1 — worktree creation produces the executor
# =============================================================================


class TestWorktreeCreationProducesTheExecutor:
    def test_creation_produces_a_non_empty_executor(self, main_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """The generated executor is on disk, non-empty, and reported present."""
        calls = _stub_generation(monkeypatch, _CREATION_MARKER)

        payload = _create_worktree()

        assert calls == [_PLAN_ID], f'the shared seam was not the production mechanism (calls={calls})'
        assert payload['status'] == 'success', payload
        executor = _worktree_executor(Path(payload['worktree_path']))
        assert executor.is_file()
        assert executor.stat().st_size > 0
        assert executor.read_text(encoding='utf-8') == _CREATION_MARKER
        assert payload['executor_in_worktree'] == 'present'
        assert 'executor_reason' not in payload, 'a present executor carries no absence reason'

    def test_creation_copies_the_main_executor_when_generation_fails(
        self, main_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The FIX-2 fallback still serves a checkout that cannot generate.

        Generation is left REAL: the fixture tree has no ``marketplace/`` to
        discover, so the generator lands no file and the seam must fall through
        to the copy. Stubbing the seam here would skip the fallback it is
        supposed to exercise.
        """
        payload = _create_worktree()

        assert payload['status'] == 'success', payload
        executor = _worktree_executor(Path(payload['worktree_path']))
        assert executor.read_text(encoding='utf-8') == _MAIN_EXECUTOR_BODY
        assert payload['executor_in_worktree'] == 'present'

    def test_creation_reports_absent_without_failing_the_creation(
        self, main_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Neither mechanism is possible: the worktree still exists, verbatim absent.

        Both mechanisms are REAL: generation has no marketplace tree to discover
        and main carries no executor to copy, which is the one shape that leaves
        the slot empty. The creation must still succeed and say so.
        """
        (main_repo / '.plan' / 'execute-script.py').unlink()

        payload = _create_worktree()

        assert payload['status'] == 'success', 'an absent executor must never fail the creation'
        assert payload['executor_in_worktree'] == 'absent'
        assert 'no main executor available to copy from' in payload['executor_reason']
        assert not _worktree_executor(Path(payload['worktree_path'])).exists()

    def test_phase_five_move_in_still_produces_its_own_executor(
        self, main_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The lifecycle's move-in keeps generating: the lane's change is additive."""
        _stub_generation(monkeypatch, _CREATION_MARKER)
        created = _create_worktree()
        worktree = Path(created['worktree_path'])

        _stub_generation(monkeypatch, _MOVE_IN_MARKER)
        result = _live_prepare_execute().run_prepare_execute(_prepare_ns())

        assert result['status'] == 'success', result
        assert result['action'] == 'moved'
        assert result['worktree_executor_generated'] is True
        assert _worktree_executor(worktree).read_text(encoding='utf-8') == _MOVE_IN_MARKER

    def test_resume_heals_an_executor_less_worktree(self, main_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """``worktree_exists`` still produces the slot and reports its verdict.

        A worktree created before this verb produced executors is exactly the
        state a resume runs into, and the lane reads the verdict from this call.
        Reporting the resume without filling the slot would leave every later
        build on the degraded routing path.
        """
        _stub_generation(monkeypatch, _CREATION_MARKER)
        created = _create_worktree()
        executor = _worktree_executor(Path(created['worktree_path']))
        executor.unlink()

        payload = _create_worktree()

        assert payload['status'] == 'error'
        assert payload['error'] == 'worktree_exists'
        assert payload['executor_in_worktree'] == 'present'
        assert executor.read_text(encoding='utf-8') == _CREATION_MARKER

    def test_resume_leaves_a_usable_executor_alone(self, main_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """A resume must not regenerate over — or copy main's executor onto — a good slot.

        Re-running generation on every plain resume would be waste, and a
        transient failure there would fall back to main's older surface and undo a
        refresh this worktree had already taken.
        """
        _stub_generation(monkeypatch, _CREATION_MARKER)
        created = _create_worktree()
        executor = _worktree_executor(Path(created['worktree_path']))
        calls = _stub_generation(monkeypatch, None)

        payload = _create_worktree()

        assert payload['error'] == 'worktree_exists'
        assert payload['executor_in_worktree'] == 'present'
        assert calls == [], 'the resume ran the production seam over a usable executor'
        assert executor.read_text(encoding='utf-8') == _CREATION_MARKER

    def test_resume_without_a_plan_local_reports_absent_instead_of_writing(
        self, main_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A pre-existing directory with no ``.plan/local`` is reported, never filled.

        The generator resolves its output by walking up from cwd, so healing a
        directory that has no worktree ``.plan/local`` would land in the CALLER's
        tree. The resume answers ``absent`` with the reason instead.
        """
        stray = main_repo / '.plan' / 'local' / 'worktrees' / _PLAN_ID
        stray.mkdir(parents=True)
        calls = _stub_generation(monkeypatch, _CREATION_MARKER)

        payload = _create_worktree()

        assert payload['error'] == 'worktree_exists'
        assert payload['executor_in_worktree'] == 'absent'
        assert payload['executor_reason'] == 'worktree_plan_local_absent'
        assert calls == [], 'the seam must not run without the worktree plan-local directory'
        assert not _worktree_executor(stray).exists()

    def test_resume_refuses_a_symlinked_plan_local(self, main_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """A symlinked ``.plan/local`` is refused: the walk behind it leaves the worktree."""
        stray = main_repo / '.plan' / 'local' / 'worktrees' / _PLAN_ID
        elsewhere = main_repo / 'elsewhere'
        (stray / '.plan').mkdir(parents=True)
        elsewhere.mkdir()
        (stray / '.plan' / 'local').symlink_to(elsewhere, target_is_directory=True)
        calls = _stub_generation(monkeypatch, _CREATION_MARKER)

        payload = _create_worktree()

        assert payload['executor_in_worktree'] == 'absent'
        assert payload['executor_reason'] == 'worktree_plan_local_absent'
        assert calls == []
        assert not (elsewhere / 'execute-script.py').exists(), 'a write escaped through the symlink'


# =============================================================================
# D2 — the refresh verb resolves the plan's own new script
# =============================================================================


class TestWorktreeExecutorRefresh:
    def test_the_verb_is_registered_on_the_scripts_own_parser(self) -> None:
        """Registration IS reachability: the executor derives its surface from this parser.

        A verb absent here is absent from every generated executor's embedded
        surface, and a generated executor refuses a subcommand its surface does
        not list — so this asserts the half of "reachable through the executor"
        that the parser owns, without needing a vendored bundle tree.
        """
        ns = parse_ns(*_GIT_WF, 'worktree-executor-refresh', '--plan-id', 'P')

        assert ns.plan_id == 'P'

    def test_the_refresh_maps_a_script_the_branch_added(
        self, generated_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The rebuilt notation map carries a script that did not exist at creation.

        Only the MAP is asserted here, not a before/after refusal: an executor
        whose own worktree carries ``marketplace/bundles`` resolves an unmapped
        notation through its tree-walking legs (the template's leg 0 on OpenCode,
        legs 3 and 4 elsewhere), so an added script is never refused for being
        absent from the map. The map is what the verb rebuilds, and that is what
        this asserts.
        """
        created = _create_worktree()
        assert created['status'] == 'success', created
        worktree = Path(created['worktree_path'])
        executor = _worktree_executor(worktree)
        assert 'beta.py' not in executor.read_text(encoding='utf-8')

        _seed_demo_script(worktree, 'beta', 'added on the branch')
        subprocess.run(['git', '-C', str(worktree), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(worktree), 'commit', '-q', '-m', 'add beta'], check=True)

        monkeypatch.setattr(git_workflow, '_resolve_worktree_path_for_plan', lambda _plan_id: (worktree, None))
        payload = git_workflow.cmd_worktree_executor_refresh(Namespace(plan_id=_PLAN_ID))

        assert payload['executor_regenerated'] is True, payload
        assert 'beta.py' in executor.read_text(encoding='utf-8')

        after = _run_executor(executor, 'plan-marshall:demo:beta', '--help')
        assert after.returncode == 0, after.stdout + after.stderr
        assert 'usage' in after.stdout.lower(), after.stdout

    @staticmethod
    def _add_branch_notation(worktree: Path) -> None:
        """Add the nested ``plan-marshall:demo:beta`` script and commit it on the branch."""
        _seed_nested_demo_script(worktree, 'beta', 'added on the branch')
        subprocess.run(['git', '-C', str(worktree), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(worktree), 'commit', '-q', '-m', 'add nested beta'], check=True)

    def test_a_branch_added_notation_does_not_resolve_without_the_refresh(
        self, generated_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Matched control: the pre-refresh executor does not resolve the new notation."""
        _seed_inventory_stub(generated_repo)
        created = _create_worktree()
        assert created['status'] == 'success', created
        worktree = Path(created['worktree_path'])
        executor = _worktree_executor(worktree)
        self._add_branch_notation(worktree)

        before = _run_executor(executor, 'plan-marshall:demo:beta', '--help')

        assert before.returncode != 0, before.stdout + before.stderr
        assert 'plan-marshall:demo:beta' in before.stdout + before.stderr

    def test_the_refresh_makes_the_branch_added_notation_resolve_through_the_worktree_executor(
        self, generated_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """After the refresh, the worktree's executor dispatches the new notation."""
        _seed_inventory_stub(generated_repo)
        created = _create_worktree()
        assert created['status'] == 'success', created
        worktree = Path(created['worktree_path'])
        executor = _worktree_executor(worktree)
        self._add_branch_notation(worktree)
        monkeypatch.setattr(git_workflow, '_resolve_worktree_path_for_plan', lambda _plan_id: (worktree, None))

        payload = git_workflow.cmd_worktree_executor_refresh(Namespace(plan_id=_PLAN_ID))

        assert payload['status'] == 'success', payload
        assert payload['executor_regenerated'] is True, payload
        assert 'plan-marshall:demo:beta' in executor.read_text(encoding='utf-8')
        after = _run_executor(executor, 'plan-marshall:demo:beta', '--help')
        assert after.returncode == 0, after.stdout + after.stderr
        assert 'usage' in after.stdout.lower(), after.stdout

    def test_refresh_refuses_a_plan_without_a_worktree(self, main_repo: Path) -> None:
        """The canonical resolver's refusal is propagated unchanged."""
        payload = git_workflow.cmd_worktree_executor_refresh(Namespace(plan_id='no-such-plan'))

        assert payload['status'] == 'error'
        assert payload['error'] == 'plan_resolution_failed'

    def test_a_failed_refresh_reports_no_regeneration_and_keeps_the_old_slot(
        self, main_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The PRODUCTION path: generation fails for real over a usable older executor.

        The seam is restored to its real implementation after creation, so this
        exercises the copy guard itself rather than a stub: the fixture has no
        marketplace to generate from, main's executor exists (the copy WOULD
        succeed), and the refresh must still leave the slot byte-identical and
        report ``executor_regenerated: false``.
        """
        seam_module = _live_prepare_execute()
        real_generate = seam_module._generate_worktree_executor
        _stub_generation(monkeypatch, _CREATION_MARKER)
        created = _create_worktree()
        worktree = Path(created['worktree_path'])
        executor = _worktree_executor(worktree)
        before = executor.read_text(encoding='utf-8')
        monkeypatch.setattr(seam_module, '_generate_worktree_executor', real_generate)

        monkeypatch.setattr(git_workflow, '_resolve_worktree_path_for_plan', lambda _plan_id: (worktree, None))
        payload = git_workflow.cmd_worktree_executor_refresh(Namespace(plan_id=_PLAN_ID))

        assert payload['executor_regenerated'] is False, payload
        assert payload['executor_in_worktree'] == 'present'
        assert executor.read_text(encoding='utf-8') == before, 'the refresh replaced the slot'

    def test_the_refresh_forbids_the_copy_fallback(self, main_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """The verb calls the seam with ``allow_copy=False`` and leaves the slot alone.

        Copying main's executor over the worktree's would restore main's surface —
        the staleness a refresh exists to remove — while reporting a regeneration.
        """
        _stub_generation(monkeypatch, _CREATION_MARKER)
        created = _create_worktree()
        worktree = Path(created['worktree_path'])
        executor = _worktree_executor(worktree)
        _stub_generation(monkeypatch, None)
        seam = _live_prepare_execute().produce_worktree_executor
        seen: dict[str, bool] = {}

        def spy(path: Path, plan_id: str, *, allow_copy: bool = True) -> dict:
            seen['allow_copy'] = allow_copy
            verdict: dict = seam(path, plan_id, allow_copy=allow_copy)
            return verdict

        monkeypatch.setattr(git_workflow, '_produce_worktree_executor', spy)
        monkeypatch.setattr(git_workflow, '_resolve_worktree_path_for_plan', lambda _plan_id: (worktree, None))

        payload = git_workflow.cmd_worktree_executor_refresh(Namespace(plan_id=_PLAN_ID))

        assert seen['allow_copy'] is False, 'the refresh allowed the copy fallback'
        assert payload['executor_regenerated'] is False
        assert executor.read_text(encoding='utf-8') == _CREATION_MARKER

    def test_refresh_falls_back_to_the_structural_probe(self, main_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """A lane worktree has no status record, and must still be refreshable.

        The runbook lane never runs the phases that write
        ``status.metadata.worktree_path``, so the canonical read answers with
        nothing for a lane id while its worktree exists. Without the structural
        fallback the verb would return ``plan_resolution_failed`` and the lane,
        which treats a failed refresh as a blocker, would stop.
        """
        _stub_generation(monkeypatch, _CREATION_MARKER)
        created = _create_worktree()
        worktree = Path(created['worktree_path'])
        assert (worktree / '.git').exists(), 'the fixture worktree carries no git link'
        monkeypatch.setattr(
            git_workflow,
            '_resolve_worktree_path_for_plan',
            lambda _plan_id: (None, {'status': 'error', 'error': 'plan_resolution_failed'}),
        )
        _stub_generation(monkeypatch, _MOVE_IN_MARKER)

        payload = git_workflow.cmd_worktree_executor_refresh(Namespace(plan_id=_PLAN_ID))

        assert payload['status'] == 'success', payload
        assert payload['worktree'] == str(worktree)
        assert payload['executor_regenerated'] is True

    def test_refresh_still_refuses_when_neither_channel_resolves(
        self, main_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """No metadata AND no structural slot: the resolver's error is returned."""
        monkeypatch.setattr(
            git_workflow,
            '_resolve_worktree_path_for_plan',
            lambda _plan_id: (None, {'status': 'error', 'error': 'plan_resolution_failed'}),
        )

        payload = git_workflow.cmd_worktree_executor_refresh(Namespace(plan_id='no-such-plan'))

        assert payload['status'] == 'error'
        assert payload['error'] == 'plan_resolution_failed'

    def test_refresh_refuses_a_path_that_is_not_a_worktree(
        self, main_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A stale recorded path is reported, never re-created as an empty worktree."""
        stray = main_repo / 'not-a-worktree'
        stray.mkdir()

        monkeypatch.setattr(git_workflow, '_resolve_worktree_path_for_plan', lambda _plan_id: (stray, None))
        payload = git_workflow.cmd_worktree_executor_refresh(Namespace(plan_id=_PLAN_ID))

        assert payload['executor_regenerated'] is False
        assert payload['executor_in_worktree'] == 'absent'
        assert payload['executor_reason'] == 'worktree_plan_local_absent'
        assert not (stray / '.plan' / 'execute-script.py').exists()
