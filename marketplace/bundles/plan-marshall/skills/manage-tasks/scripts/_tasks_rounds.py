#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Verification rounds: the per-task counter and the limit it is held to.

A round is one ``update --status pending --count-verification-round``. The
counter lives in the task record, so it survives the reset and belongs to the
task. The contract is stated in ``standards/task-contract.md`` § "Verification
Rounds".
"""

from typing import Any

#: The task-record field holding the number of counted rounds. Absent means none.
VERIFICATION_ROUNDS_FIELD = 'verification_rounds'

#: Error code of the option on a call that does not reset the task to ``pending``.
VERIFICATION_ROUND_REQUIRES_RESET = 'verification_round_requires_reset'
#: Error code of a stored counter that is not a non-negative integer.
VERIFICATION_ROUNDS_UNREADABLE = 'verification_rounds_unreadable'
#: Error code of a limit that marshal.json does not answer with a non-negative integer.
VERIFICATION_ROUND_LIMIT_UNREADABLE = 'verification_round_limit_unreadable'

_LIMIT_KEY = 'plan.phase-5-execute.max_iterations'


class RoundRefused(Exception):
    """A round that cannot be counted; the caller writes nothing.

    Attributes:
        code: The error code the refusal is reported under.
    """

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


def _is_count(value: Any) -> bool:
    """Report whether ``value`` is a non-negative integer; a boolean is not a count."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def read_round_limit() -> int:
    """Return ``plan.phase-5-execute.max_iterations`` as ``manage-config`` answers it.

    A readable marshal.json without the key means the shipped default. The
    import is in-function: ``_config_core`` resolves its paths when it is
    imported, and only a counted reset needs them.

    Raises:
        RoundRefused: when marshal.json is absent or unreadable, when a section
            on the way to the key is not an object, or when the value is not a
            non-negative integer.
    """
    from _config_core import load_config
    from _config_defaults import DEFAULT_PLAN_EXECUTE

    try:
        section: Any = load_config()
    except (OSError, ValueError) as exc:
        raise RoundRefused(f'{_LIMIT_KEY} cannot be read: {exc}', VERIFICATION_ROUND_LIMIT_UNREADABLE) from exc
    for key in ('plan', 'phase-5-execute'):
        section = section.get(key, {})
        if not isinstance(section, dict):
            raise RoundRefused(
                f'{_LIMIT_KEY} cannot be read: {key} in marshal.json is not an object',
                VERIFICATION_ROUND_LIMIT_UNREADABLE,
            )
    limit = section.get('max_iterations', DEFAULT_PLAN_EXECUTE['max_iterations'])
    if not _is_count(limit):
        raise RoundRefused(
            f'{_LIMIT_KEY} must be a non-negative integer, got {limit!r}', VERIFICATION_ROUND_LIMIT_UNREADABLE
        )
    return int(limit)


def count_round(task: dict[str, Any]) -> dict[str, Any]:
    """Count one round on ``task``, unless its limit is spent.

    Args:
        task: The task record; its counter is raised in place when a round is left.

    Returns:
        ``count`` (the rounds counted so far, this one included), ``limit`` and
        ``limit_spent``, which is true when no round was left and none was counted.

    Raises:
        RoundRefused: when the stored counter or the limit cannot be read.
    """
    count = task.get(VERIFICATION_ROUNDS_FIELD, 0)
    if not _is_count(count):
        raise RoundRefused(
            f'{VERIFICATION_ROUNDS_FIELD} must be a non-negative integer, got {count!r}',
            VERIFICATION_ROUNDS_UNREADABLE,
        )
    limit = read_round_limit()
    if count >= limit:
        return {'count': count, 'limit': limit, 'limit_spent': True}
    task[VERIFICATION_ROUNDS_FIELD] = count + 1
    return {'count': count + 1, 'limit': limit, 'limit_spent': False}
