# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared in-process driver for a ``manage-findings`` ``main()`` invocation.

``@safe_main`` makes ``main()`` always call ``sys.exit``, and argparse reads the
process-global ``sys.argv``. Every test module that drives the CLI in-process
needs the same three lines around that, so they live here once rather than in a
per-module copy that can drift.
"""

import sys


def run_main(module, monkeypatch, capsys, argv) -> tuple[int, str]:
    """Drive ``module.main()`` with ``argv`` and return ``(exit_code, stdout)``.

    Args:
        module: The loaded ``manage-findings`` module (its ``main`` is invoked).
        monkeypatch: The pytest ``monkeypatch`` fixture, used to patch ``sys.argv``.
        capsys: The pytest ``capsys`` fixture, used to read the emitted TOON.
        argv: The arguments after the script name.

    Returns:
        The exit code ``main()`` raised and everything it printed to stdout.
    """
    monkeypatch.setattr(sys, 'argv', ['manage-findings', *argv])
    try:
        module.main()
    except SystemExit as exc:
        # ``SystemExit.code`` is ``int | str | None``; a non-int carries a message
        # and exits as 1, exactly as the interpreter would.
        code = exc.code if isinstance(exc.code, int) else 1
    else:
        raise AssertionError('main() returned without exiting; @safe_main is not applied')
    return code, capsys.readouterr().out
