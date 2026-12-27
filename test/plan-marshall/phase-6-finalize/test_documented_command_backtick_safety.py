#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""No shell command the finalize skill documents holds a backtick inside double quotes.

Inside double quotes a shell reads a backtick as the start of a command substitution, so a
documented command whose message names a path or a field in backticks runs that name as a
command when it is copied. Single quotes, and a backslash before the backtick, keep it text.

A documented command is a line that begins with a command word, with its continuation
lines. The fences of the document are not consulted: some of its blocks close with a fence
that carries an info string, so a fence parser places prose inside a block.
"""

from __future__ import annotations

import re

import pytest

from conftest import get_skill_dir

_SKILL = get_skill_dir('plan-marshall', 'phase-6-finalize') / 'SKILL.md'

#: A line that begins a command: the executor call (bare, or assigned to a name), or ``git``.
_COMMAND_START = re.compile(r'\s*(?:[A-Za-z_]+\s*=\s*)?(?:python3 \.plan/execute-script\.py|git) ')


def _shell_commands(text: str) -> list[tuple[int, str]]:
    """Return ``(line number, command)`` per documented command, continuation lines folded."""
    lines = text.splitlines()
    commands: list[tuple[int, str]] = []
    cursor = 0
    while cursor < len(lines):
        started, command = cursor + 1, lines[cursor]
        if _COMMAND_START.match(command) is None:
            cursor += 1
            continue
        while command.rstrip().endswith('\\') and cursor + 1 < len(lines):
            cursor += 1
            command = command.rstrip()[:-1] + ' ' + lines[cursor].strip()
        cursor += 1
        commands.append((started, command))
    return commands


def _has_backtick_in_double_quotes(command: str) -> bool:
    """Whether an unescaped backtick stands inside a double-quoted part of ``command``."""
    quote = ''
    escaped = False
    for character in command:
        if escaped:
            escaped = False
        elif character == '\\' and quote != "'":
            escaped = True
        elif quote == "'":
            quote = '' if character == "'" else quote
        elif character == '"':
            quote = '' if quote else '"'
        elif character == "'" and not quote:
            quote = "'"
        elif character == '`' and quote == '"':
            return True
    return False


@pytest.mark.parametrize(
    ('message', 'unsafe'),
    [
        ('"the `status` field is unreadable"', True),
        ("'the `status` field is unreadable'", False),
        ('"the \\`status\\` field is unreadable"', False),
        ('"the status field is unreadable"', False),
        ('\'the "quoted" `status` field\'', False),
    ],
    ids=['double-quoted', 'single-quoted', 'escaped', 'no-backtick', 'double-quotes-inside-single'],
)
def test_a_backtick_is_unsafe_only_inside_double_quotes(message: str, unsafe: bool) -> None:
    """The only variable is how the message that holds the backticks is quoted."""
    text = (
        '```bash\n'
        'python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \\\n'
        f'  decision --plan-id {{plan_id}} --level WARN --message {message}\n'
        '```\n'
    )

    found = [line for line, command in _shell_commands(text) if _has_backtick_in_double_quotes(command)]

    assert found == ([2] if unsafe else []), found


def test_a_command_named_inside_a_sentence_and_a_comment_line_are_not_read() -> None:
    """The control is the same text on a line of its own."""
    quoted = 'git commit -m "the `status` field"'

    prose = _shell_commands(f'Run {quoted} by hand.\n\n```bash\n# {quoted}\n```\n')
    command = _shell_commands(f'```bash\n{quoted}\n```\n')

    assert prose == []
    assert command == [(2, quoted)]


def test_the_skill_documents_shell_commands() -> None:
    """A sweep over no command would pass whatever the document holds."""
    assert len(_shell_commands(_SKILL.read_text(encoding='utf-8'))) > 5


def test_no_documented_command_holds_a_backtick_inside_double_quotes() -> None:
    """Each documented command runs as written when it is copied into a shell."""
    commands = _shell_commands(_SKILL.read_text(encoding='utf-8'))

    unsafe = [
        f'line {line}: {command.strip()[:160]}'
        for line, command in commands
        if _has_backtick_in_double_quotes(command)
    ]

    assert not unsafe, f'{_SKILL} documents a command a shell would run a substitution in:\n' + '\n'.join(unsafe)
