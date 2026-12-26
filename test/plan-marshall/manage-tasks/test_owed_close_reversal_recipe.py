#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The documented reversal check of an owed close can be followed to a closed task.

The commands are taken out of the recipe's section in ``execution.md`` and run
as written, with only the placeholders filled in: against a real repository,
through the real parsers, on a task whose approved decisions no check can judge.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import _task_artifacts as _artifacts
import pytest
from _manage_tasks_fixtures import add_basic_task, cmd_finalize_step, step_module
from toon_parser import parse_toon

from conftest import get_skill_dir, load_script_module, parse_ns

_PLAN = 'owed-recipe'
_HEADING = '#### The reversal check of an owed close'
_EXECUTOR = 'python3 .plan/execute-script.py '
_CHECK = 'plan-marshall:phase-5-execute:reversal_check'
_OUTLINE = 'plan-marshall:manage-solution-outline:manage-solution-outline'
_TASKS = 'plan-marshall:manage-tasks:manage-tasks'

_reversal_check = load_script_module(
    'plan-marshall', 'phase-5-execute', 'reversal_check.py', module_name='_owed_recipe_reversal_check'
)


def _execution_text() -> str:
    path = get_skill_dir('plan-marshall', 'plan-marshall') / 'workflow' / 'execution.md'
    text: str = path.read_text(encoding='utf-8')
    return text


def _recipe() -> str:
    """The recipe's section, up to the next heading of its level or above."""
    text = _execution_text()
    assert f'{_HEADING}\n' in text, 'execution.md states no recipe for the reversal check of an owed close'
    return re.split(r'\n#{1,4} ', text.split(f'{_HEADING}\n', 1)[1], maxsplit=1)[0]


def _commands(notation: str, verb: str) -> list[list[str]]:
    """The argument lists of every executor call to ``notation verb`` in the recipe, in order."""
    blocks = re.findall(r'```bash\n(.*?)```', _recipe(), flags=re.DOTALL)
    calls = [shlex.split(re.sub(r'\\\s*\n', ' ', block)) for block in blocks if _EXECUTOR in block]
    return [call[3:] for call in calls if call[2:4] == [notation, verb]]


def _fill(argv: list[str], values: dict[str, str]) -> list[str]:
    filled = [re.sub(r'\{(\w+)\}', lambda found: values[found.group(1)], argument) for argument in argv]
    assert not [argument for argument in filled if '{' in argument], filled
    return filled


@dataclass
class _Owed:
    """An owed task on a real branch, and the values the recipe's placeholders stand for."""

    plan_dir: Path
    values: dict[str, str]

    def record(self) -> dict[str, Any]:
        record: dict[str, Any] = json.loads((self.plan_dir / 'tasks' / 'TASK-001.json').read_text(encoding='utf-8'))
        return record

    def check(self, argv: list[str], capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
        """Run one ``reversal_check`` command of the recipe and return its envelope."""
        capsys.readouterr()
        assert _reversal_check.main(_fill(argv, self.values)) == 0
        printed: dict[str, Any] = parse_toon(capsys.readouterr().out)
        assert printed['status'] == 'success', printed
        return printed

    def close(self) -> dict[str, Any]:
        (argv,) = _commands(_TASKS, 'finalize-step')
        script = ('plan-marshall', 'manage-tasks', 'manage-tasks.py')
        result: dict[str, Any] = cmd_finalize_step(parse_ns(*script, *_fill(argv, self.values), register=False))
        return result


@pytest.fixture
def owed(plan_context, tmp_path, monkeypatch) -> _Owed:
    """An owed task that committed its change; its one approved decision records no ``check``."""
    root = tmp_path / 'repo'
    (root / 'src').mkdir(parents=True)
    env = {**os.environ, 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1'}

    def _git(*argv: str) -> str:
        identity = ('-c', 'user.name=Test', '-c', 'user.email=test@example.com')
        command = ['git', '-C', str(root), *identity, *argv]
        return subprocess.run(command, check=True, capture_output=True, text=True, env=env).stdout.strip()

    def _commit(content: str) -> str:
        (root / 'src' / 'a.py').write_text(content, encoding='utf-8')
        _git('add', '--', 'src/a.py')
        _git('commit', '-q', '-m', 'write')
        return _git('rev-parse', 'HEAD')

    _git('init', '-q', '-b', 'main')
    start = _commit('keep\n')
    _commit('keep\nadded\n')
    monkeypatch.setattr(_artifacts, 'cwd_checkout_root', lambda: str(root))
    monkeypatch.setattr(step_module, 'cwd_checkout_root', lambda: str(root))

    add_basic_task(plan_id=_PLAN, title='Owed', deliverable=1, steps=['src/a.py'])
    plan_dir = Path(plan_context.plan_dir_for(_PLAN))
    task_file = plan_dir / 'tasks' / 'TASK-001.json'
    task = json.loads(task_file.read_text(encoding='utf-8'))
    task.update(status='in_progress', verification_owed=True, task_start_sha=start)
    task_file.write_text(json.dumps(task, indent=2), encoding='utf-8')
    (plan_dir / 'work').mkdir(exist_ok=True)
    approved = {'deliverable': 1, 'criterion': 'the parser stays strict', 'decision': 'operator approved'}
    snapshot = {'schema': 'criteria-snapshot/1', 'authorized_changes': [approved]}
    (plan_dir / 'work' / 'criteria-snapshot.json').write_text(json.dumps(snapshot), encoding='utf-8')
    (plan_dir / 'status.json').write_text('{"metadata": {}}', encoding='utf-8')
    files = {name: str(tmp_path / name) for name in ('decisions_file', 'diff_file', 'verdict_file')}
    fixed = {'plan_id': _PLAN, 'n': '1', 'last': '1', 'worktree': str(root), 'task_start_sha': start}
    return _Owed(plan_dir=plan_dir, values={**fixed, **files})


def _write_decisions(owed: _Owed) -> list[str]:
    """Assemble the document as the recipe says: the returned records, plus one recorded in prose only."""
    (argv,) = _commands(_OUTLINE, 'criteria-decisions')
    script = ('plan-marshall', 'manage-solution-outline', 'manage-solution-outline.py')
    args = parse_ns(*script, *_fill(argv, owed.values), register=False)
    returned = args.func(args)
    assert returned['status'] == 'success', returned
    prose = {'id': 'outline-1', 'statement': 'The parser reports the first error only'}
    decisions = [*returned['decisions'], prose]
    Path(owed.values['decisions_file']).write_text(json.dumps({'decisions': decisions}), encoding='utf-8')
    return [str(decision['id']) for decision in decisions]


@pytest.mark.parametrize('confirmed', [True, False], ids=['followed-to-the-end', 'control-reading-not-named'])
def test_the_recipe_closes_a_task_whose_decisions_only_a_reading_can_judge(owed, capsys, confirmed):
    """The confirmed run closes the owed task; the control leaves out only the confirmed run."""
    decision_ids = _write_decisions(owed)
    (diff,) = _commands(_CHECK, 'diff')
    first_check, confirming_check = _commands(_CHECK, 'check')

    owed.check(diff, capsys)
    unread = owed.check(first_check, capsys)['not_checkable']
    assert unread == decision_ids
    if confirmed:
        owed.values['confirmed_ids'] = ','.join(unread)
        owed.check(confirming_check, capsys)
    result = owed.close()

    if confirmed:
        assert result['status'] == 'success', result
        assert owed.record()['status'] == 'done'
        assert owed.record()['reversal_verdict']['confirmed_by_reading'] == decision_ids
    else:
        assert result['error'] == 'reversal_not_checkable_unconfirmed', result
        assert owed.record()['status'] == 'in_progress'


def test_the_recipe_is_stated_once_and_both_closes_point_to_it():
    """The green close and the planned-failure close name the section instead of restating its calls."""
    text = _execution_text()
    recipe = _recipe()
    title = _HEADING.lstrip('# ')
    (green,) = [line for line in text.splitlines() if line.strip().startswith('| `success` |')]
    planned = text.split('#### Closing an owed task on a planned failure\n', 1)[1].split('\n#', 1)[0]

    assert f'§ "{title}"' in green
    assert f'§ "{title}"' in planned
    for once in ('--decisions {decisions_file}', '--confirmed-reading {confirmed_ids}', f'{_CHECK} diff'):
        assert once in recipe
        assert once not in text.replace(recipe, '')


def test_the_owed_close_describes_the_present_state_only():
    """The check is called through the executor, and no sentence tells of a time before a flag."""
    text = _execution_text()

    assert 'reversal_check.py check' not in text
    assert 'before this flag existed' not in text
