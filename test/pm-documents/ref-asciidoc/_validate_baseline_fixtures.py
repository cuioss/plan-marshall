# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared repository fixture, page texts and call helper for the ``validate --baseline-ref`` tests."""

import subprocess
from pathlib import Path

import pytest

from conftest import get_script_path, parse_ns

SCRIPT_PATH = get_script_path('pm-documents', 'ref-asciidoc', 'asciidoc.py')

HEADER = """= Page
:toc: left
:toclevels: 3
:toc-title: Table of Contents
:sectnums:
:source-highlighter: highlight.js

"""
CLEAN = HEADER + 'A paragraph.\n'
OLD = 'Old intro:\n* old item\n\nText.\n\n'
NEW = 'New intro:\n* new item\n\nText.\n\n'

GIT_CONFIG = (
    '-c',
    'user.name=t',
    '-c',
    'user.email=t@example.invalid',
    '-c',
    'commit.gpgsign=false',
    '-c',
    'core.hooksPath=/dev/null',
    '-c',
    'core.autocrlf=false',
)


def git(repo: Path, *args: str) -> str:
    """Run git in ``repo`` with a configuration of its own and return its stripped output."""
    result = subprocess.run(
        ['git', '-C', str(repo), *GIT_CONFIG, *args], capture_output=True, text=True, check=True, timeout=30
    )
    return result.stdout.strip()


def commit(repo: Path) -> None:
    """Commit everything in the working tree."""
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '-m', 'state')


@pytest.fixture
def repo(tmp_path):
    """Return a git repository whose HEAD holds one file that is not AsciiDoc."""
    root = tmp_path / 'repo'
    root.mkdir()
    git(root, 'init', '-q')
    (root / 'README.txt').write_text('x\n', encoding='utf-8')
    commit(root)
    return root


def validate(path: Path, ref: str | None = 'HEAD') -> dict:
    """Run the verb the parser binds, so option, default and handler are the real ones."""
    option = [] if ref is None else [f'--baseline-ref={ref}']
    args = parse_ns(
        'pm-documents', 'ref-asciidoc', 'asciidoc.py', 'validate', '--path', str(path), *option, register=False
    )
    result: dict = args.func(args)
    return result


def reported(result: dict) -> list[str]:
    """What each reported finding names: a list's lead line, an attribute or a reference."""
    return [
        issue.get('context') or issue.get('attribute') or issue.get('reference')
        for entry in result['files']
        for issue in entry['issues']
    ]
