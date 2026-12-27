#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A repeated failure runs its owning fix task again, up to the round limit.

Two halves of one contract. The behaviour half drives the real findings store
and the real task records through the calls the "All owned" branch of
``execution.md`` documents. The document half checks that the branch, the branch
for new fix tasks and the steps of ``phase-5-execute`` name that call, that the
rule has one home, and that no shipped document has a reader keep the counter.

Each document detector runs over the shipped text and over the same text with
one element removed, so a detector that stopped discriminating fails here too.
"""

from __future__ import annotations

import json
import re
import shlex

import _config_core
import pytest
from _build_parse import Issue
from _build_shared import _store_build_findings
from _findings_core import query_findings, resolve_finding
from _manage_tasks_fixtures import (
    _core,
    _finalize_step_ns,
    _next_ns,
    _read_ns,
    _update_ns,
    add_basic_task,
    cmd_finalize_step,
    cmd_loop_exit_guard,
    cmd_next,
    cmd_read,
    cmd_update,
)

from conftest import MARKETPLACE_ROOT, parse_ns

_SKILLS = MARKETPLACE_ROOT / 'plan-marshall' / 'skills'
_EXECUTION_MD = _SKILLS / 'plan-marshall' / 'workflow' / 'execution.md'
_PHASE_5 = _SKILLS / 'phase-5-execute' / 'SKILL.md'
_TASK_CONTRACT = _SKILLS / 'manage-tasks' / 'standards' / 'task-contract.md'
_TASKS_SKILL = _SKILLS / 'manage-tasks' / 'SKILL.md'

_PLAN_ID = 'owned-failure-rounds'
_LIMIT = 2
_OPTION = '--count-verification-round'
_COUNTED_CALL = f'--status pending {_OPTION}'
_RULE_HEADING = '### Verification Rounds'
_RULE_TITLE = '§ "Verification Rounds"'
_END_HEADING = '#### Ending the rounds of a task'
_END_TITLE = '§ "Ending the rounds of a task"'

#: The rule of the "All owned" branch that names the owners to reset.
_RESET_AN_OWNER_THAT_RAN = 'Reset every owner that is `in_progress`'
#: The rule it replaced, which passed over an owner with an open step.
_RESET_AN_OWED_OWNER_ONLY = 'Reset every owner whose verification is owed and that has no open step'
_STOP_ON_REFUSAL = 'A call that returns `status: error`'
_STOP_AT_LIMIT = 'A call that returns `limit_spent: true`'

#: What the "All owned" branch must say, keyed by the part of the contract it carries.
_ALL_OWNED_ELEMENTS = {
    'dispatches no triage': 'SKIP the `verification-feedback` dispatch',
    'resets every owner that has run': _RESET_AN_OWNER_THAT_RAN,
    'whatever its steps say': 'whether one of its steps is open or not',
    'covers a build handed back as running': 'handed back as `running`',
    'names the counted call': _COUNTED_CALL,
    'cites the rule': _RULE_TITLE,
    'leaves a pending owner alone': 'is not reset and no round is counted for it',
    'clears the way for the owner': 'when it owns none of the findings and still has an open step',
    'stops at a blocked owner': 'An owner that is `blocked`',
    'stops on a refused call': _STOP_ON_REFUSAL,
    'names the error to the operator': 'name the error and its task to the operator',
    'never dispatches after a refusal': 'do not dispatch',
    'keeps the earlier resets': 'stay reset and counted',
    'branches on the spent limit': _STOP_AT_LIMIT,
    'names the end of the rounds': _END_TITLE,
    'keeps the empty set out': 'An empty UNION pending set never takes this branch',
}

#: The steps of the "All owned" branch, in the order the branch must state them.
_ALL_OWNED_ORDER = ('An owner that is `blocked`', _RESET_AN_OWNER_THAT_RAN, _STOP_ON_REFUSAL, _STOP_AT_LIMIT)

#: What the branch for new fix tasks must say.
_NEW_FIX_TASK_ELEMENTS = {
    'names the counted call': _COUNTED_CALL,
    'cites the rule': _RULE_TITLE,
    'branches on the spent limit': '`limit_spent: true`',
    'names the end of the rounds': _END_TITLE,
    'stops on a refused call': _STOP_ON_REFUSAL,
}

#: What the steps of a failed verification task must say before the findings are filed.
_LEAF_ELEMENTS = {
    'leaves the count to the reset': 'neither counts nor checks',
    'names the counted call': _COUNTED_CALL,
    'cites the rule': _RULE_TITLE,
    'names the outcome at the limit': '`blocked` instead of `pending`',
}

#: What the end of the rounds must say.
_END_ELEMENTS = {
    'reports to the operator': 'Tell the operator',
    'names the task': 'number and title',
    'names the findings': 'open finding',
    'names the fixes left over': 'fix tasks that are still `pending`',
    'does not dispatch': 'Do not dispatch phase-5-execute',
    'does not advance the phase': 'do not transition to `6-finalize`',
    'denies a clean exit': 'does not count a `blocked`, `failed` or `infeasible` task',
    'names the way back': 'without `--count-verification-round`',
    'names the way on without the task': 'To go on without the task',
    'leaves a line to find the task by': 'Verification rounds ended for TASK-{N}',
    'holds for an owner of a pending finding': 'A pending finding is owned by such a task',
    'holds for a task whose findings are resolved': (
        'A task that a `Verification rounds ended` line in the work log names is still `blocked`'
    ),
    'ends with the decision of the operator': 'no later decision-log line records',
    'makes the conditions deny it': 'is no clean exit while one of these holds',
    'frees the dependants': 'out of the `depends_on` of every task that names it',
    'gives blocked one meaning': 'the rounds of the task have ended and the operator decides',
    'resets the other owed owners': 'still owed are reset with the counted call before the next dispatch',
    'warns about the plain reset': 'is `blocked` again by its next red build',
    'names where the counter shows': '`manage-tasks read` shows it as `verification_rounds`',
}

#: A document that has its reader set a task ``blocked``.
_SETS_BLOCKED_RE = re.compile(
    r'\b(?:mark(?:s|ed|ing)?|set(?:s|ting)?|flag(?:s|ged|ging)?)\s+(?:(?:the|a|that|this|its?)\s+)?(?:task\s+)?(?:as\s+)?`?blocked\b',
    re.IGNORECASE,
)
#: A sentence that describes the counted reset, or forbids the write, sets nothing by hand.
_NOT_AN_INSTRUCTION_RE = re.compile(
    r'\breset\b|\bnot\b|\bnever\b|\bneither\b|\bno longer\b|\binstead of\b', re.IGNORECASE
)

#: What the queue peek before a dispatch must say about an empty queue.
_PEEK_ELEMENTS = {
    'knows the exception': 'while a condition in step 3',
    'denies a clean exit': 'this is no clean exit',
    'names the end of the rounds': _END_TITLE,
}

#: What the fence before the phase boundary must say.
_FENCE_ELEMENTS = {'knows the exception': 'outside the exception the pre-dispatch queue peek above names'}

#: What the transition guard of the dispatched phase must say.
_GUARD_ELEMENTS = {
    'knows the exception': 'While a condition in step 3',
    'names the end of the rounds': _END_TITLE,
    'does not advance the phase': 'do NOT call `manage-status transition`, whatever the two gates say',
}

#: What the rule's one home must say.
_RULE_ELEMENTS = {
    'names the option': _OPTION,
    'names the counter': '`verification_rounds`',
    'names the limit': 'plan.phase-5-execute.max_iterations',
    'names the result': '`verification_round`',
    'names the branch field': 'limit_spent',
    'refuses a bad counter': 'verification_rounds_unreadable',
    'refuses an unreadable limit': 'verification_round_limit_unreadable',
    'refuses another status': 'verification_round_requires_reset',
    'keeps the operator free': 'has no limit',
}

#: The retired hand-kept counter, or an instruction to keep the stored one by hand.
_HAND_COUNTER_RE = re.compile(
    r'verify_iteration|\b(?:increment|raise|read|set|bump)\s+(?:the\s+)?`?verification_rounds\b', re.IGNORECASE
)

_DOCS = sorted(MARKETPLACE_ROOT.rglob('*.md'))

assert _DOCS, f'No markdown document found under {MARKETPLACE_ROOT} — the sweep would pass over an empty population'


# --- the calls the branch documents -------------------------------------------


@pytest.fixture
def owned_failure(plan_context, tmp_path, monkeypatch) -> str:
    """A failing build owned by a fix task that ran, is owed, and saw the same failure again."""
    marshal = tmp_path / 'marshal.json'
    marshal.write_text(json.dumps({'plan': {'phase-5-execute': {'max_iterations': _LIMIT}}}), encoding='utf-8')
    monkeypatch.setattr(_config_core, 'MARSHAL_PATH', marshal)
    plan_context.plan_dir_for(_PLAN_ID)

    _report_failure()
    add_basic_task(plan_id=_PLAN_ID, title='Fix the build', deliverable=1, steps=['src/Main.py'], origin='fix')
    resolved = resolve_finding(
        _PLAN_ID, str(_pending()[0]['hash_id']), 'fixed', detail='Will be addressed by TASK-1', fix_task_number=1
    )
    assert resolved['status'] == 'success'
    assert _pending() == []

    _run_until_owed()
    _report_failure()
    return _PLAN_ID


def _report_failure(file: str = 'src/Main.py') -> None:
    issue = Issue(
        file=file,
        line=10,
        message='Compile failed: missing import',
        severity='error',
        category='compilation',
    )
    stored = _store_build_findings(plan_id=_PLAN_ID, tool_name='python', issues=[issue], command_str='verify')
    assert stored[:3] == (1, 1, [])


def _pending() -> list[dict]:
    result = query_findings(_PLAN_ID, finding_type='build-error', resolution='pending')
    assert result['status'] == 'success'
    return list(result['findings'])


def _run_until_owed() -> None:
    call = _finalize_step_ns(plan_id=_PLAN_ID, task=1, step=1, outcome='done')
    call.verification_owed = True
    assert cmd_finalize_step(call)['verification_owed'] is True


def _owner_status() -> str:
    """Return the status of the task that owns every pending finding."""
    owners = {finding.get('fix_task_number') for finding in _pending()}
    assert owners == {1}, 'the repeated failure must be owned by the fix task, not new'
    return str(cmd_read(_read_ns(plan_id=_PLAN_ID, number=1))['task']['status'])


def _owed_ids() -> list[int]:
    args = parse_ns(
        'plan-marshall', 'manage-tasks', 'manage-tasks.py', 'loop-exit-guard', '--plan-id', _PLAN_ID, register=False
    )
    return list(cmd_loop_exit_guard(args)['owed_ids'])


def _reset(*extra: str, task: int = 1) -> dict:
    """Run the reset with arguments built by the real parser."""
    args = parse_ns(
        'plan-marshall',
        'manage-tasks',
        'manage-tasks.py',
        'update',
        '--plan-id',
        _PLAN_ID,
        '--task-number',
        str(task),
        '--status',
        'pending',
        *extra,
        register=False,
    )
    result: dict = cmd_update(args)
    return result


def _selected() -> int | None:
    chosen = cmd_next(_next_ns(plan_id=_PLAN_ID))['next']
    return None if chosen is None else int(chosen['task_number'])


def test_the_counted_reset_makes_the_owner_of_a_repeated_failure_run_again(owned_failure):
    """The control is the state before the call: the owner is open, and nothing can run."""
    assert _owner_status() == 'in_progress'
    assert _owed_ids() == [1], 'the branch finds the owner to reset in this list'
    assert _selected() is None

    result = _reset(_OPTION)

    assert result['verification_round'] == {'count': 1, 'limit': _LIMIT, 'limit_spent': False}
    assert _selected() == 1


def test_a_failed_task_that_owns_nothing_is_reset_so_the_owner_runs_first(owned_failure):
    """The control is the owner's reset alone: the open task that saw the failure still comes first."""
    add_basic_task(plan_id=_PLAN_ID, title='Verify the build', deliverable=1, steps=['src/Main.py'])
    opened = cmd_update(_update_ns(plan_id=_PLAN_ID, number=2, status='in_progress'))
    assert opened['status'] == 'success'

    _reset(_OPTION)
    assert _selected() == 2

    result = _reset(_OPTION, task=2)

    assert result['verification_round'] == {'count': 1, 'limit': _LIMIT, 'limit_spent': False}
    assert _selected() == 1


def test_a_failure_that_never_goes_away_ends_with_a_blocked_owner(owned_failure):
    """The same finding stays owned by the same task, and the rounds stop at the limit."""
    rounds = 0
    while not _reset(_OPTION)['verification_round']['limit_spent']:
        rounds += 1
        assert rounds <= _LIMIT, 'the counted reset passed its limit'
        _run_until_owed()
        _report_failure()

    assert rounds == _LIMIT
    assert _owner_status() == 'blocked'
    assert _selected() is None

    _reset()
    assert _selected() == 1, 'the operator can still run the task again'


# --- the "All owned" branch, run as the document states it --------------------

_SECOND_FILE = 'src/Other.py'
_ENDED_STATUSES = ('blocked', 'failed', 'infeasible')

#: Which owners a rule of the branch resets, keyed by the sentence that states the rule.
_RESET_RULES = {
    _RESET_AN_OWNER_THAT_RAN: lambda task: task['status'] == 'in_progress',
    _RESET_AN_OWED_OWNER_ONLY: lambda task: (
        task.get('verification_owed') is True
        and not any(step['status'] in ('pending', 'in_progress') for step in task['steps'])
    ),
}


def _record(task: int) -> dict:
    path = _core.find_task_file(_core.get_tasks_dir(_PLAN_ID), task)
    assert path is not None
    record: dict = _core.parse_task_file(path.read_text(encoding='utf-8'))
    return record


def _record_bytes(task: int) -> bytes:
    path = _core.find_task_file(_core.get_tasks_dir(_PLAN_ID), task)
    assert path is not None
    content: bytes = path.read_bytes()
    return content


def _set_field(task: int, **fields: object) -> None:
    path = _core.find_task_file(_core.get_tasks_dir(_PLAN_ID), task)
    assert path is not None
    path.write_text(_core.format_task_file({**_record(task), **fields}).rstrip('\n') + '\n', encoding='utf-8')


def _stated_reset_rule():
    """Return the reset rule the shipped branch states; exactly one must be stated."""
    passage = _passage('all-owned')
    stated = [rule for sentence, rule in _RESET_RULES.items() if sentence in passage]
    assert len(stated) == 1, 'the branch must state exactly one rule for the owners to reset'
    return stated[0]


def _all_owned_round(
    *,
    option: tuple[str, ...] = (_OPTION,),
    order: tuple[str, ...] = ('ended-on-entry', 'resets'),
    stop_at_limit: bool = True,
    stop_on_refusal: bool = True,
) -> str:
    """Run the "All owned" branch once and name what follows: ``ended``, ``refused`` or ``dispatch``.

    The owners are read from the pending findings, and the owners to reset are
    chosen by the rule the shipped document states. The keyword arguments are the
    three stops of the branch, so a test can take one away.
    """
    owners = sorted({int(finding['fix_task_number']) for finding in _pending()})
    assert owners, 'an empty pending set never takes this branch'
    resets = _stated_reset_rule()
    for step in order:
        if step == 'ended-on-entry':
            if any(_record(owner)['status'] in _ENDED_STATUSES for owner in owners):
                return 'ended'
            continue
        for owner in owners:
            if not resets(_record(owner)):
                continue
            result = _reset(*option, task=owner)
            if result['status'] == 'error':
                if stop_on_refusal:
                    return 'refused'
                continue
            if stop_at_limit and result.get('verification_round', {}).get('limit_spent'):
                return 'ended'
    return 'dispatch'


def _open(task: int) -> None:
    """The leaf takes the task up: it is ``in_progress`` with its step still open."""
    assert cmd_update(_update_ns(plan_id=_PLAN_ID, number=task, status='in_progress'))['status'] == 'success'


@pytest.fixture
def handed_back(plan_context, tmp_path, monkeypatch) -> str:
    """A red build whose finding a fix task owns, the task open and its build handed back as running."""
    marshal = tmp_path / 'marshal.json'
    marshal.write_text(json.dumps({'plan': {'phase-5-execute': {'max_iterations': _LIMIT}}}), encoding='utf-8')
    monkeypatch.setattr(_config_core, 'MARSHAL_PATH', marshal)
    plan_context.plan_dir_for(_PLAN_ID)
    _own_a_failure('src/Main.py', task=1)
    _open(1)
    _report_failure()
    return _PLAN_ID


def _own_a_failure(file: str, *, task: int) -> None:
    """Report a failure in ``file`` and hand it to a new fix task with that number."""
    _report_failure(file)
    add_basic_task(plan_id=_PLAN_ID, title=f'Fix {file}', deliverable=1, steps=[file], origin='fix')
    unowned = [finding for finding in _pending() if finding.get('fix_task_number') is None]
    assert len(unowned) == 1
    resolved = resolve_finding(
        _PLAN_ID,
        str(unowned[0]['hash_id']),
        'fixed',
        detail=f'Will be addressed by TASK-{task}',
        fix_task_number=task,
    )
    assert resolved['status'] == 'success'


@pytest.fixture
def two_owners(handed_back) -> str:
    """Two red findings, each owned by an open fix task whose build was handed back."""
    _own_a_failure(_SECOND_FILE, task=2)
    _open(2)
    _report_failure(_SECOND_FILE)
    assert {finding['fix_task_number'] for finding in _pending()} == {1, 2}
    return _PLAN_ID


def _handed_back_and_red_again() -> None:
    assert _selected() == 1
    _open(1)
    _report_failure()


def test_a_build_handed_back_as_running_and_red_each_time_blocks_its_owner_at_the_limit(handed_back):
    """The owner never becomes owed, and every repeated round is counted all the same."""
    assert _record(1)['status'] == 'in_progress'
    assert 'verification_owed' not in _record(1)
    rounds = 0
    while (outcome := _all_owned_round()) == 'dispatch':
        rounds += 1
        assert rounds <= _LIMIT, 'a round ran that the branch did not count'
        assert _record(1)['verification_rounds'] == rounds
        _handed_back_and_red_again()

    assert (outcome, rounds) == ('ended', _LIMIT)
    assert _record(1)['status'] == 'blocked'


def test_the_same_rounds_without_the_counted_call_leave_no_counter(handed_back):
    """Control: the reset without the option runs the owner again and counts nothing."""
    for _ in range(_LIMIT + 2):
        assert _all_owned_round(option=()) == 'dispatch'
        _handed_back_and_red_again()

    assert 'verification_rounds' not in _record(1)


def test_a_pending_owner_is_neither_reset_nor_counted(handed_back):
    """An owner that has not run since its reset has had no further round."""
    assert _all_owned_round() == 'dispatch'
    before = _record_bytes(1)
    assert _record(1)['status'] == 'pending'
    _report_failure()

    assert _all_owned_round() == 'dispatch'

    assert _record_bytes(1) == before


def test_an_owner_blocked_on_entry_ends_the_rounds_and_nothing_is_reset(two_owners):
    """The control is the reversed order of the steps, which counts a round beside a blocked owner."""
    _set_field(1, status='blocked')
    before = _record_bytes(2)

    assert _all_owned_round() == 'ended'
    assert _record_bytes(2) == before

    assert _all_owned_round(order=('resets', 'ended-on-entry')) == 'ended'
    assert _record(2)['verification_rounds'] == 1


def test_an_owner_reaching_its_limit_in_the_round_ends_the_rounds(two_owners):
    """The control is the branch without that stop, which dispatches beside a blocked owner."""
    _set_field(2, verification_rounds=_LIMIT)

    assert _all_owned_round() == 'ended'
    assert _record(1)['verification_rounds'] == 1, 'the owner before it was reset and counted'
    assert _record(2)['status'] == 'blocked'

    _set_field(2, status='in_progress')
    _open(1)
    assert _all_owned_round(stop_at_limit=False) == 'dispatch'
    assert _record(2)['status'] == 'blocked'


def test_a_refused_call_for_the_second_owner_stops_the_run_after_the_first_was_reset(two_owners):
    """The control is the branch without that stop, which dispatches after an error."""
    _set_field(2, verification_rounds='two')
    refused = _record_bytes(2)

    assert _all_owned_round() == 'refused'
    assert _record(1)['status'] == 'pending'
    assert _record(1)['verification_rounds'] == 1
    assert _record_bytes(2) == refused, 'a refused call writes nothing'

    _open(1)
    assert _all_owned_round(stop_on_refusal=False) == 'dispatch'
    assert _record_bytes(2) == refused


def test_read_shows_the_counter(handed_back):
    """The operator sees how many rounds a task has had; a task without a counter shows none."""
    assert cmd_read(_read_ns(plan_id=_PLAN_ID, number=1))['task']['verification_rounds'] == 0

    _all_owned_round()

    assert cmd_read(_read_ns(plan_id=_PLAN_ID, number=1))['task']['verification_rounds'] == 1


# --- the documents ------------------------------------------------------------


def _section(text: str, heading: str) -> str:
    """Return the body under ``heading``, up to the next heading of its level or above."""
    level = len(heading) - len(heading.lstrip('#'))
    assert f'{heading}\n' in text, f'section {heading!r} not found'
    body = text.split(f'{heading}\n', 1)[1]
    stops = [body.find(f'\n{"#" * depth} ') for depth in range(1, level + 1)]
    return body[: min((stop for stop in stops if stop >= 0), default=len(body))]


def _between(text: str, start: str, end: str) -> str:
    assert text.count(start) == 1, f'expected {start!r} once, found {text.count(start)}'
    return text.split(start, 1)[1].split(end, 1)[0]


def _passage(name: str) -> str:
    """Return one passage of the contract, whitespace collapsed."""
    execution = _EXECUTION_MD.read_text(encoding='utf-8')
    phase_5 = _PHASE_5.read_text(encoding='utf-8')
    passages = {
        'all-owned': lambda: _between(execution, '- **All owned (', '- **Empty pending set'),
        'new-fix-tasks': lambda: _between(execution, '- If `fix_tasks_created > 0` →', '- If `fix_tasks_created == 0`'),
        'steps-11a-11b': lambda: _between(phase_5, '**11a**:', '**11c**:'),
        'step-11e': lambda: _between(phase_5, '- If `fix_tasks_created > 0` →', '- If `fix_tasks_created == 0`'),
        'peek': lambda: _between(execution, 'Inspect the returned TOON:', '- **`status: continue`**'),
        'fence': lambda: _between(
            execution, '**Boundary-call fence** — the existing', '### Verification-feedback triage'
        ),
        'transition-guard': lambda: _between(phase_5, '**Combine the two verdicts.**', '**If EITHER gate refused**'),
        'end': lambda: _section(execution, _END_HEADING),
        'rule': lambda: _section(_TASK_CONTRACT.read_text(encoding='utf-8'), _RULE_HEADING),
    }
    return ' '.join(passages[name]().split())


def _missing(text: str, elements: dict[str, str]) -> list[str]:
    """Name every contract element ``text`` does not state."""
    return [name for name, phrase in elements.items() if phrase not in text]


_CONTRACT = {
    'all-owned': _ALL_OWNED_ELEMENTS,
    'new-fix-tasks': _NEW_FIX_TASK_ELEMENTS,
    'steps-11a-11b': _LEAF_ELEMENTS,
    'step-11e': _NEW_FIX_TASK_ELEMENTS,
    'peek': _PEEK_ELEMENTS,
    'fence': _FENCE_ELEMENTS,
    'transition-guard': _GUARD_ELEMENTS,
    'end': _END_ELEMENTS,
    'rule': _RULE_ELEMENTS,
}

_CONTRACT_ELEMENTS = [(passage, element) for passage, elements in _CONTRACT.items() for element in elements]

assert _CONTRACT_ELEMENTS, 'No contract element listed — the damaged-passage control would run no case'


@pytest.mark.parametrize('passage', _CONTRACT)
def test_each_passage_states_its_whole_part_of_the_contract(passage):
    assert _missing(_passage(passage), _CONTRACT[passage]) == []


@pytest.mark.parametrize(('passage', 'element'), _CONTRACT_ELEMENTS)
def test_a_passage_losing_one_element_is_reported(passage, element):
    """Control: the shipped passage with a single element removed is no longer complete."""
    damaged = _passage(passage).replace(_CONTRACT[passage][element], '')

    assert element in _missing(damaged, _CONTRACT[passage])


def test_the_rule_has_one_home():
    """Only the task contract carries the section; the skill's own document links to it."""
    homes = [path for path in _DOCS if f'\n{_RULE_HEADING}\n' in path.read_text(encoding='utf-8')]

    assert homes == [_TASK_CONTRACT]
    assert _OPTION in _TASKS_SKILL.read_text(encoding='utf-8')
    assert _RULE_TITLE in _TASKS_SKILL.read_text(encoding='utf-8')


def test_no_shipped_document_has_a_reader_keep_the_counter():
    """The script counts; a document that has its reader do it brings back an unenforced limit."""
    offenders = {
        path.relative_to(MARKETPLACE_ROOT).as_posix(): hits
        for path in _DOCS
        if (hits := _HAND_COUNTER_RE.findall(path.read_text(encoding='utf-8')))
    }

    assert not offenders, f'{len(_DOCS)} documents swept; these have a reader keep the counter: {offenders}'


@pytest.mark.parametrize(
    ('text', 'found'),
    [
        ("increment `verify_iteration` in the verification task's metadata", True),
        ('Read `verification_rounds` from the task record.', True),
        ('raise the `verification_rounds` counter', True),
        ('The call raises `verification_rounds` in the task record.', False),
        ('| `verification_rounds` | integer | No | Counted rounds |', False),
    ],
    ids=['retired-counter', 'read-by-hand', 'raise-by-hand', 'what-the-call-does', 'field-row'],
)
def test_the_detector_tells_an_instruction_from_a_description(text, found):
    assert bool(_HAND_COUNTER_RE.search(text)) is found


# --- the order of the branch, its command, and the one meaning of blocked ------


def _out_of_order(passage: str) -> list[str]:
    """Name every step of the "All owned" branch that does not stand after the one before it."""
    positions = [passage.find(step) for step in _ALL_OWNED_ORDER]
    return [
        step
        for step, position, previous in zip(_ALL_OWNED_ORDER[1:], positions[1:], positions, strict=False)
        if not -1 < previous < position
    ]


def test_the_branch_states_its_steps_in_the_order_they_run():
    """Control: the shipped passage with two neighbouring steps exchanged is reported, for every pair."""
    passage = _passage('all-owned')

    assert _out_of_order(passage) == []
    for first, second in zip(_ALL_OWNED_ORDER, _ALL_OWNED_ORDER[1:], strict=False):
        exchanged = passage.replace(first, '\0').replace(second, first).replace('\0', second)
        assert _out_of_order(exchanged), f'exchanging {first!r} and {second!r} went unnoticed'


def _printed_task_commands(text: str) -> list[list[str]]:
    """Return the arguments of every ``manage-tasks`` call a fenced block of ``text`` prints."""
    notation = 'plan-marshall:manage-tasks:manage-tasks'
    commands = []
    for block in re.findall(r'```bash\n(.*?)```', text, flags=re.DOTALL):
        for line in re.sub(r'\\\n\s*', ' ', block).splitlines():
            if notation in line:
                arguments = shlex.split(line.split(notation, 1)[1])
                named = [argument.replace('{plan_id}', _PLAN_ID) for argument in arguments]
                commands.append([re.sub(r'\{\w+\}', '1', argument) for argument in named])
    return commands


def test_each_task_command_the_triage_section_prints_is_one_the_parser_takes():
    """The section prints the counted call, and the real parser reads every call it prints."""
    execution = _EXECUTION_MD.read_text(encoding='utf-8')
    section = _between(execution, '### Verification-feedback triage', '### Post-return `escalate_ask`')
    commands = _printed_task_commands(section)

    assert ['update', '--plan-id', _PLAN_ID, '--task-number', '1', '--status', 'pending', _OPTION] in commands
    for arguments in commands:
        parsed = parse_ns('plan-marshall', 'manage-tasks', 'manage-tasks.py', *arguments, register=False)
        assert parsed.plan_id == _PLAN_ID


def _has_a_reader_set_blocked(text: str) -> list[str]:
    """Return every sentence or table cell of ``text`` that tells its reader to set a task ``blocked``."""
    return [
        ' '.join(sentence.split())
        for line in text.splitlines()
        for sentence in re.split(r'\||(?<=[.;:])\s+', line)
        if _SETS_BLOCKED_RE.search(sentence) and not _NOT_AN_INSTRUCTION_RE.search(sentence)
    ]


def test_no_shipped_document_has_a_reader_set_a_task_blocked():
    """Only the counted reset sets ``blocked``: a failed verification leaves its task open."""
    offenders = {
        path.relative_to(MARKETPLACE_ROOT).as_posix(): hits
        for path in _DOCS
        if (hits := _has_a_reader_set_blocked(path.read_text(encoding='utf-8')))
    }

    assert not offenders, f'{len(_DOCS)} documents swept; these have a reader set a task blocked: {offenders}'


@pytest.mark.parametrize(
    ('text', 'found'),
    [
        ('If still failing after max iterations: mark task as `blocked` and record details.', True),
        ('- Mark task `blocked` with reason `no_changes_detected`', True),
        ('If verification fails, mark task as `blocked`.', True),
        ('| Implementation not found | Check the dependencies. If yes → mark task as blocked. If no → note it |', True),
        (
            'This is a verification task — do NOT modify source files. If verification fails, mark task as `blocked`.',
            True,
        ),
        ('When they are spent, that reset sets the task `blocked` instead of `pending`.', False),
        ('Leave the task open and do not set it `blocked`.', False),
        ('| the limit or more | Sets the task `blocked` instead of `pending`; reopens no step |', False),
    ],
    ids=[
        'after-iterations',
        'no-changes',
        'verification-task',
        'missing-implementation',
        'after-a-negated-sentence',
        'the-reset',
        'forbidden',
        'rule-table',
    ],
)
def test_the_blocked_detector_tells_an_instruction_from_the_reset(text, found):
    assert bool(_has_a_reader_set_blocked(text)) is found
