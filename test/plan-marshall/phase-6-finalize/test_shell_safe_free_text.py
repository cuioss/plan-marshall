#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Free text reaches a verb unchanged, and every printed command is one its parser takes.

Three halves of one contract over the workflow documents that pass on text a
person, a build, a reviewer or a plan title wrote:

* a detector finds a command template that puts such a text in double quotes, or
  literal backticks inside double quotes, and each document names the one rule
  instead of repeating it;
* the ``pr create`` template of ``create-pr.md`` runs through a real shell with a
  stub in place of the executor, and the title arrives byte for byte;
* every executor call the changed documents print is read by the real parser of
  the script it names.

Free text is told from an identifier by the flag that carries it: the flags in
``_FREE_TEXT_FLAGS`` take prose, while a path, a notation or a pattern is no
text of that kind and is not in the detector's population.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import shlex
import subprocess
import sys

import pytest

from conftest import MARKETPLACE_ROOT, parse_ns

_SKILLS = MARKETPLACE_ROOT / 'plan-marshall' / 'skills'
_RULE_HOME = _SKILLS / 'phase-6-finalize' / 'workflow' / 'functional-review.md'
_CREATE_PR = _SKILLS / 'phase-6-finalize' / 'workflow' / 'create-pr.md'
_PHASE_5 = _SKILLS / 'phase-5-execute' / 'SKILL.md'

#: The documents whose command templates carry free text.
_FREE_TEXT_DOCS = {
    'create-pr': _CREATE_PR,
    'adr-propose': _SKILLS / 'phase-6-finalize' / 'workflow' / 'adr-propose.md',
    'lessons-capture': _SKILLS / 'phase-6-finalize' / 'workflow' / 'lessons-capture.md',
    'planning-outline': _SKILLS / 'plan-marshall' / 'workflow' / 'planning-outline.md',
    'q-gate-validation': _SKILLS / 'plan-marshall' / 'workflow' / 'q-gate-validation.md',
    'phase-3-outline': _SKILLS / 'phase-3-outline' / 'SKILL.md',
    'outline-workflow-detail': _SKILLS / 'phase-3-outline' / 'standards' / 'outline-workflow-detail.md',
    'detect-change-type': _SKILLS / 'phase-3-outline' / 'workflow' / 'detect-change-type.md',
}

#: Every changed document that prints executor calls.
_COMMAND_DOCS = {
    **_FREE_TEXT_DOCS,
    'phase-5-execute': _PHASE_5,
    'execute-task': _SKILLS / 'execute-task' / 'SKILL.md',
    'execution': _SKILLS / 'plan-marshall' / 'workflow' / 'execution.md',
    'triage': _SKILLS / 'plan-marshall' / 'workflow' / 'triage.md',
    'verification-feedback': _SKILLS / 'plan-marshall' / 'workflow' / 'verification-feedback.md',
    'phase-5-workflow': _SKILLS / 'phase-5-execute' / 'standards' / 'workflow.md',
    'manage-tasks': _SKILLS / 'manage-tasks' / 'SKILL.md',
    'task-contract': _SKILLS / 'manage-tasks' / 'standards' / 'task-contract.md',
    'manage-solution-outline': _SKILLS / 'manage-solution-outline' / 'SKILL.md',
    'plan-orchestrator': _SKILLS / 'plan-orchestrator' / 'SKILL.md',
    'orchestrate': _SKILLS / 'plan-orchestrator' / 'workflow' / 'orchestrate.md',
    'planning-compliance': MARKETPLACE_ROOT
    / 'pm-plugin-development'
    / 'skills'
    / 'verification-mode'
    / 'standards'
    / 'planning-compliance.md',
}

assert all(path.is_file() for path in _COMMAND_DOCS.values()), 'a listed document is missing'

_FREE_TEXT_FLAGS = ('--message', '--title', '--detail', '--display-detail', '--value', '--reason')
_PLACEHOLDER_RE = re.compile(r'\{[^{}\n]+\}')
_RULE_TITLE = 'Shell-safe free text in command templates'
_RULE_ANCHOR = '#shell-safe-free-text-in-command-templates'
#: Sentences only the rule's home states.
_RULE_BODY = ('Escape each embedded single quote as', 'Never put interpolated text in double quotes')


# --- reading the command templates of a document -------------------------------


def _commands(text: str) -> list[str]:
    """Return every command line a ``bash`` block of ``text`` prints, continuations joined."""
    commands = []
    for block in re.findall(r'^[ \t]*```bash\n(.*?)^[ \t]*```', text, flags=re.DOTALL | re.MULTILINE):
        for line in re.sub(r'\\\n\s*', ' ', block).splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith('#'):
                commands.append(stripped)
    return commands


def _closing(command: str, start: int) -> int:
    quote, position = command[start], start + 1
    while position < len(command):
        if command[position] == '\\' and quote == '"':
            position += 2
            continue
        if command[position] == quote:
            return position
        position += 1
    return len(command)


def _quoted_spans(command: str) -> list[tuple[str, str, str]]:
    """Return ``(flag, quote, content)`` for every quoted span of a shell command line."""
    spans = []
    previous, word, position = '', '', 0
    while position < len(command):
        char = command[position]
        if char in '\'"':
            end = _closing(command, position)
            spans.append((word.rstrip('=') or previous, char, command[position + 1 : end]))
            position = end + 1
        elif char == '\\':
            word += command[position : position + 2]
            position += 2
        else:
            if char.isspace():
                previous, word = (word, '') if word else (previous, '')
            else:
                word += char
            position += 1
    return spans


def _offences(text: str) -> list[str]:
    """Name every template of ``text`` that lets the shell read free text."""
    found = []
    for command in _commands(text):
        for flag, quote, content in _quoted_spans(command):
            if quote != '"':
                continue
            if '`' in content:
                found.append(f'backticks inside double quotes: {flag} "{content}"')
            elif flag in _FREE_TEXT_FLAGS and _PLACEHOLDER_RE.search(content):
                found.append(f'free text in double quotes: {flag} "{content}"')
    return found


def _fence(command: str) -> str:
    return f'```bash\n{command}\n```\n'


# --- the detector ---------------------------------------------------------------


@pytest.mark.parametrize('name', _FREE_TEXT_DOCS)
def test_no_listed_document_puts_free_text_where_the_shell_reads_it(name):
    text = _FREE_TEXT_DOCS[name].read_text(encoding='utf-8')

    assert _commands(text), f'{name} prints no command — the detector would pass over nothing'
    assert _offences(text) == []


@pytest.mark.parametrize(
    ('command', 'found'),
    [
        ('ci pr create --title "{pr_title}" --plan-id {plan_id}', True),
        (
            'manage-findings qgate add \\\n  --title "User: {feedback summary}" \\\n  --detail "{full feedback text}"',
            True,
        ),
        ('manage-logging work --level INFO --message "[ERROR] dirty: {file_list}"', True),
        ('manage-findings qgate add --detail "touches skill `{bundle}:{skill}` here"', True),
        ('manage-logging work --message "literal with `backticks` and no placeholder"', True),
        ("ci pr create --title '{pr_title}' --plan-id {plan_id}", False),
        ("manage-findings qgate add --detail 'touches skill `{bundle}:{skill}` here'", False),
        ("manage-logging work --message 'the deliverable'\\''s files: {file_list}'", False),
        ('manage-logging work --message "[STATUS] Starting"', False),
        ('manage-findings qgate add --file-path "{consumer_path}" --plan-id {plan_id}', False),
        ('architecture search --content --literal --pattern "{bundle}:{skill_name}:"', False),
    ],
    ids=[
        'title',
        'continued-lines',
        'message',
        'backticks-around-placeholder',
        'backticks-alone',
        'single-quoted-title',
        'single-quoted-backticks',
        'escaped-single-quote',
        'no-placeholder',
        'path',
        'pattern',
    ],
)
def test_the_detector_tells_a_shell_read_text_from_a_safe_one(command, found):
    assert bool(_offences(_fence(command))) is found


def test_the_detector_reads_an_indented_block():
    """A template inside a list item is indented with its fence."""
    indented = '  ```bash\n  ci pr create \\\n    --title "{pr_title}"\n  ```\n'

    assert _offences(indented) == ['free text in double quotes: --title "{pr_title}"']


@pytest.mark.parametrize('name', _FREE_TEXT_DOCS)
def test_each_listed_document_names_the_rule_and_does_not_repeat_it(name):
    text = _FREE_TEXT_DOCS[name].read_text(encoding='utf-8')

    assert _RULE_TITLE in text or _RULE_ANCHOR in text
    assert [sentence for sentence in _RULE_BODY if sentence in text] == []


def test_the_rule_has_its_body_in_one_home():
    """Control: the sentences the documents must not repeat are the ones the home states."""
    home = _RULE_HOME.read_text(encoding='utf-8')

    assert f'## {_RULE_TITLE}\n' in home
    assert [sentence for sentence in _RULE_BODY if sentence not in home] == []


# --- the pr create template through a real shell --------------------------------

_STUB = 'import json, sys\nopen("argv.json", "w", encoding="utf-8").write(json.dumps(sys.argv[1:]))\n'
_PROBE = 'TITLE_PROBE'

_TITLES = {
    'backticks': 'Fix `echo ran` handling',
    'dollar': f'Cost is ${_PROBE} and $(echo ran) now',
    'single-quote': "Don't lose the operator's text",
    'all-three': f"Don't run `echo ran` for ${_PROBE}",
}


def _pr_create_template() -> str:
    templates = [command for command in _commands(_CREATE_PR.read_text(encoding='utf-8')) if ' pr create ' in command]
    assert len(templates) == 1, 'create-pr.md must print the pr create call once'
    return templates[0]


def _escaped(title: str) -> str:
    """Substitute a value the way the rule states: each single quote closed, escaped, reopened."""
    return title.replace("'", "'\\''")


def _run(template: str, title: str, tmp_path) -> list[str] | None:
    """Render ``template`` with ``title`` and run it in bash; return the argv the stub saw."""
    stub = tmp_path / 'stub.py'
    stub.write_text(_STUB, encoding='utf-8')
    recorded = tmp_path / 'argv.json'
    recorded.unlink(missing_ok=True)
    command = template.replace(
        'python3 .plan/execute-script.py', f'{shlex.quote(sys.executable)} {shlex.quote(str(stub))}'
    )
    for name, value in {
        'pr_title': title,
        'worktree_path': shlex.quote(str(tmp_path)),
        'plan_id': 'sample-plan',
        'base_branch': 'main',
        'label_args': '',
    }.items():
        command = command.replace('{' + name + '}', value)
    subprocess.run(
        ['bash', '-c', command],
        cwd=tmp_path,
        env={'PATH': '/usr/bin:/bin', _PROBE: 'expanded'},
        capture_output=True,
        timeout=60,
        check=False,
    )
    if not recorded.is_file():
        return None
    argv: list[str] = json.loads(recorded.read_text(encoding='utf-8'))
    return argv


def _title_seen(argv: list[str] | None) -> str | None:
    if argv is None or '--title' not in argv:
        return None
    return argv[argv.index('--title') + 1]


@pytest.mark.parametrize('edge', _TITLES)
def test_the_pr_create_template_passes_the_title_unchanged_through_a_real_shell(edge, tmp_path):
    title = _TITLES[edge]

    argv = _run(_pr_create_template(), _escaped(title), tmp_path)

    assert _title_seen(argv) == title
    assert argv is not None
    assert argv[argv.index('--plan-id') + 1] == 'sample-plan', 'the arguments after the title are intact'
    assert argv[argv.index('--base') + 1] == 'main'


def _double_quoted(template: str) -> str:
    """The same template with the title in double quotes."""
    changed = template.replace("'{pr_title}'", '"{pr_title}"')
    assert '--title "{pr_title}"' in changed
    return changed


@pytest.mark.parametrize('edge', ['backticks', 'dollar', 'all-three'])
def test_a_double_quoted_title_is_run_or_expanded_by_the_shell(edge, tmp_path):
    """Control: the one variable is the quote character around the title."""
    title = _TITLES[edge]

    seen = _title_seen(_run(_double_quoted(_pr_create_template()), title, tmp_path))

    assert seen != title
    assert seen is not None
    assert 'ran' in seen or 'expanded' in seen


def test_a_single_quote_substituted_without_its_escape_breaks_the_command(tmp_path):
    """Control for the single-quote edge: the one variable is the escape of the rule."""
    title = _TITLES['single-quote']
    single_quoted = _double_quoted(_pr_create_template()).replace('"{pr_title}"', "'{pr_title}'")

    assert _title_seen(_run(single_quoted, title, tmp_path)) != title
    assert _title_seen(_run(single_quoted, _escaped(title), tmp_path)) == title


# --- every printed executor call, read by the real parser -----------------------

_EXECUTOR = '.plan/execute-script.py'
_PLAN_ID = 'sample-plan'
#: Values for the placeholders whose argument the parser checks against a closed set.
#: ``label_args`` stands for a whole group of arguments that may be empty, so it is filled with nothing.
_SAMPLE = {'plan_id': _PLAN_ID, 'phase': '3-outline', 'kind': 'candidate-lesson', 'label_args': ''}
#: What a placeholder without a value of its own is filled with.
_FILLER = '1'
#: Values for a filled argument of a flag whose parser checks the form of its value.
_FLAG_SAMPLE = {
    '--lesson-id': '2000-01-01-00-001',
    '--hash-id': 'abcd',
    '--module': 'sample-module',
    '--domain': 'sample',
    '--phase': '3-outline',
    '--severity': 'error',
    '--plan-id': _PLAN_ID,
    '--intent': 'read',
}
#: A metavar of a usage synopsis (``--plan-id PLAN_ID``, ``--task-number N``): a
#: placeholder written without braces, filled like one. A token is one when it is
#: its flag's own name in capitals, or one of these generic stand-ins; a real
#: value in capitals (``--level INFO``) is neither.
_GENERIC_METAVARS = frozenset({'N', 'M', 'TEXT', 'NAME', 'SHA', 'PRODUCER', 'PLAN-NN', 'FILE', 'PATH'})


def _is_metavar(flag: str, token: str) -> bool:
    return token in _GENERIC_METAVARS or token == flag.lstrip('-').replace('-', '_').upper()


#: A synopsis group of alternatives, ``(--a X | --b)``; the first member is taken.
_ALTERNATIVES_RE = re.compile(r'\((--[^|()]*)\|[^()]*\)')
#: Scripts ``parse_ns`` finds no parser seam in: their ``main`` hands the parsed
#: arguments on in a way the seam does not intercept, so their printed calls are
#: not read by this check. The set is closed — a script outside it is read.
_NO_PARSER_SEAM = frozenset(
    {
        'plan-marshall:phase-5-execute:scope_creep_check',
        'plan-marshall:phase-5-execute:reversal_check',
        'plan-marshall:execute-task:assert_test_identifiers',
    }
)


def _fill(command: str) -> str:
    """Replace every placeholder by one value; an alternation takes its first member."""

    def value(match: re.Match[str]) -> str:
        name = match.group(1)
        return name.split('|')[0] if '|' in name else _SAMPLE.get(name, _FILLER)

    previous = None
    while previous != command:
        previous, command = command, re.sub(r'\{([^{}\n]*)\}', value, command)
    return command


def _executor_calls(text: str) -> list[tuple[str, list[str]]]:
    """Return ``(notation, arguments)`` for every executor call ``text`` prints.

    A call whose notation is itself a placeholder names no script and is left
    out. The executor consumes ``--audit-plan-id`` before the script parses, so
    it is taken off; an argument printed as optional, ``[--flag …]``, is too.
    """
    calls = []
    for command in _commands(text):
        if _EXECUTOR not in command:
            continue
        rest = command.split(_EXECUTOR, 1)[1].strip()
        if not rest or '{' in rest.split()[0]:
            continue
        rest = _ALTERNATIVES_RE.sub(r'\1', re.sub(r'\[--[^\]]*\]', '', rest))
        tokens = [token for token in shlex.split(_fill(rest)) if token not in ('[', ']')]
        if '|' in tokens:
            tokens = tokens[: tokens.index('|')]
        for at in range(1, len(tokens)):
            if tokens[at - 1].startswith('--') and _is_metavar(tokens[at - 1], tokens[at]):
                tokens[at] = _FILLER
            if tokens[at] == _FILLER and tokens[at - 1] in _FLAG_SAMPLE:
                tokens[at] = _FLAG_SAMPLE[tokens[at - 1]]
            elif tokens[at - 1] == '--type' and tokens[at].startswith(_FILLER):
                # A finding type built from a placeholder: the one type with a suffixed twin.
                tokens[at] = 'pr-comment' + tokens[at][len(_FILLER) :]
        while '--audit-plan-id' in tokens:
            at = tokens.index('--audit-plan-id')
            del tokens[at : at + 2]
        if tokens[1:2] == ['--project-dir']:
            # Printed ahead of the verb, the flag is taken off before the script's parser runs.
            del tokens[1:3]
        calls.append((tokens[0], tokens[1:]))
    return calls


def _refusal(notation: str, arguments: list[str]) -> str | None:
    """Return why the real parser of ``notation`` refuses ``arguments``, or ``None`` when it takes them."""
    parts = notation.split(':')
    if len(parts) != 3:
        return f'{notation} is no bundle:skill:script notation'
    stderr = io.StringIO()
    try:
        with contextlib.redirect_stderr(stderr):
            parse_ns(parts[0], parts[1], f'{parts[2]}.py', *arguments, register=False)
    except SystemExit:
        return ' '.join(stderr.getvalue().split())[-300:] or 'the parser exited'
    except Exception as error:
        return f'{type(error).__name__}: {error}'
    return None


@pytest.mark.parametrize('name', _COMMAND_DOCS)
def test_each_command_a_changed_document_prints_is_one_the_parser_takes(name):
    calls = _executor_calls(_COMMAND_DOCS[name].read_text(encoding='utf-8'))

    assert calls, f'{name} prints no executor call — the check would pass over nothing'
    refused = {
        f'{notation} {" ".join(arguments)}': reason
        for notation, arguments in calls
        if notation not in _NO_PARSER_SEAM and (reason := _refusal(notation, arguments)) is not None
    }
    assert not refused, '\n' + '\n'.join(f'{call} => {reason}' for call, reason in refused.items())


def test_the_parser_check_reports_a_command_the_parser_does_not_take():
    """Control: an invented verb and an invented flag are each reported, the real call is not."""
    notation = 'plan-marshall:manage-tasks:manage-tasks'

    assert _refusal(notation, ['read', '--plan-id', _PLAN_ID, '--task-number', '1']) is None
    assert _refusal(notation, ['peruse', '--plan-id', _PLAN_ID]) is not None
    assert _refusal(notation, ['read', '--plan-id', _PLAN_ID, '--task-number', '1', '--invented', 'x']) is not None
    assert _refusal('plan-marshall:manage-tasks:no-such-script', ['read']) is not None


def test_the_printed_pr_create_call_carries_the_title_as_one_argument():
    calls = _executor_calls(_CREATE_PR.read_text(encoding='utf-8'))
    created = [arguments for _, arguments in calls if 'create' in arguments and '--title' in arguments]

    assert len(created) == 1
    assert created[0][created[0].index('--title') + 1] == '1'


def test_the_execute_document_prints_the_executor_refresh_as_a_call_the_parser_takes():
    calls = _executor_calls(_PHASE_5.read_text(encoding='utf-8'))

    assert (
        'plan-marshall:workflow-integration-git:git-workflow',
        ['worktree-executor-refresh', '--plan-id', _PLAN_ID],
    ) in calls
    parsed = parse_ns(
        'plan-marshall',
        'workflow-integration-git',
        'git-workflow.py',
        'worktree-executor-refresh',
        '--plan-id',
        _PLAN_ID,
        register=False,
    )
    assert parsed.plan_id == _PLAN_ID
