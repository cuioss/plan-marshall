#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The rule that starts no further build while the machine is short of memory.

A build starts only while the memory the machine has available is above a reserve. Two
processes decide a start: the build wrapper at the per-directory lock
(``build_queue.run_directory_acquire``) and the ``marshalld`` daemon at admission. Both
ask :func:`memory_shortage`, so the rule has one statement:

* It never stops the last build. While no other build of the machine runs and no earlier
  build waits for memory, the next one starts whatever the reading says.
* A build that started less than :data:`RECENT_START_SECONDS` ago has not taken its
  memory yet, so each of those adds one more reserve to what must be available. Builds
  that arrive together therefore do not all start on the same reading.
* A build that memory holds back keeps its place. Its record says that it waits for
  memory (:data:`WAITS_FOR_FIELD`), and no build that arrived later starts while it
  does. The record is written anew each time the build asks, so a later build waits
  one ask of the earlier one at most once memory is back.
* Where the available memory cannot be read, or the reserve is ``0``, nothing is held
  back (:attr:`MemoryRule.in_effect`).

The rule delays a start. It ends no build and changes no order.

Usage:
    from _build_memory import memory_rule, memory_shortage

    shortage = memory_shortage(build_id, arrival, machine_builds(state, now), now, memory_rule())
    if shortage is not None:
        ...  # the build waits; shortage.describe() names the two amounts
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from _build_directory_state import MachineBuild
from _machine_config import ReserveResolution, resolve_memory_reserve

WAITS_FOR_MEMORY = 'memory'
"""``waiting_reason``: the machine has too little memory available for one more build."""

WAITS_FOR_FIELD = 'waits_for'
"""Record field of a waiting build: what alone holds it back, or absent.

Only :data:`WAITS_FOR_MEMORY` is stored. A build that its directory or the run-alone rule
holds back too does not state it: it would not start with more memory either, and so it
keeps no later build waiting for memory.
"""

MEMORY_AMOUNTS_FIELD = 'memory'
"""Record field beside :data:`WAITS_FOR_FIELD`: ``{available_mb, required_mb}`` of the last ask."""

RECENT_START_SECONDS = 120.0
"""For how long a started build counts as one that has not taken its memory yet.

A full verify of a large project compiles and checks types first and reaches its peak
about two minutes after its start, when its tests run.
"""

DEFAULT_RESERVE_DIVISOR = 3
"""The reserve is the machine's memory divided by this when nothing is set.

The reserve has to hold one more build: a full verify with parallel tests takes about
9.5 GiB at its peak on a machine with 31 GiB.
"""

MEMORY_RULE_ON = 'in_effect'
"""State of the rule: builds are held back while memory is short."""

MEMORY_RULE_OFF = 'off'
"""State of the rule: the reserve is set to ``0``."""

MEMORY_RULE_UNREADABLE = 'not_in_effect'
"""State of the rule: the available memory cannot be read here, so nothing is held back."""

_MEMINFO_PATH = Path('/proc/meminfo')
_MIB = 1024 * 1024


@dataclass(frozen=True)
class MemoryReading:
    """What the machine says about its memory, in bytes."""

    available: int
    total: int


def read_memory(path: Path | None = None) -> MemoryReading | None:
    """Return the available and the total memory of the machine, or ``None``.

    Linux states both in ``/proc/meminfo`` (``MemAvailable`` and ``MemTotal``, in kB).
    ``None`` means the reading is not offered here (another system, a kernel without
    ``MemAvailable``) or cannot be read or parsed.

    Args:
        path: The file to read; ``/proc/meminfo`` when omitted.
    """
    try:
        text = (path or _MEMINFO_PATH).read_text(encoding='utf-8', errors='replace')
    except OSError:
        return None
    found: dict[str, int] = {}
    for line in text.splitlines():
        name, _, rest = line.partition(':')
        if name in ('MemAvailable', 'MemTotal'):
            amount = rest.split()
            if not amount or not amount[0].isdigit():
                return None
            found[name] = int(amount[0]) * 1024
    if len(found) != 2 or found['MemTotal'] <= 0:
        return None
    return MemoryReading(available=found['MemAvailable'], total=found['MemTotal'])


@dataclass(frozen=True)
class MemoryRule:
    """The reserve in effect and the reading it is compared with.

    Attributes:
        reserve: The reserve in bytes; ``0`` when the rule is off or nothing was read.
        reading: The reading of the machine, or ``None`` when there is none.
        setting: Where the reserve came from (:class:`_machine_config.ReserveResolution`).
    """

    reserve: int
    reading: MemoryReading | None
    setting: ReserveResolution

    @property
    def state(self) -> str:
        """Return whether the rule holds builds back, and if not, why."""
        if self.setting.megabytes == 0:
            return MEMORY_RULE_OFF
        return MEMORY_RULE_UNREADABLE if self.reading is None else MEMORY_RULE_ON

    @property
    def in_effect(self) -> bool:
        """Return whether a build can be held back at all."""
        return self.state == MEMORY_RULE_ON and self.reserve > 0

    def report(self) -> dict[str, Any]:
        """Return the fields a status reply states about the rule."""
        return {
            'memory_rule': self.state,
            'memory_reserve_mb': megabytes(self.reserve) if self.reading is not None else self.setting.megabytes,
            'memory_reserve_source': self.setting.source,
            # Why the setting is not the one in effect; absent when it is.
            **({'memory_reserve_detail': self.setting.detail} if self.setting.detail else {}),
            'memory_available_mb': megabytes(self.reading.available) if self.reading is not None else 'unknown',
        }


def memory_rule(reading: MemoryReading | None = None) -> MemoryRule:
    """Return the rule as it stands now: the setting read again, and a fresh reading.

    Args:
        reading: A reading to use in place of the machine's own.
    """
    setting = resolve_memory_reserve()
    current = read_memory() if reading is None else reading
    if current is None:
        return MemoryRule(reserve=0, reading=None, setting=setting)
    megabytes_set = setting.megabytes
    reserve = current.total // DEFAULT_RESERVE_DIVISOR if megabytes_set is None else megabytes_set * _MIB
    return MemoryRule(reserve=reserve, reading=current, setting=setting)


def megabytes(amount: int) -> int:
    """Return an amount of bytes in whole MiB."""
    return amount // _MIB


@dataclass(frozen=True)
class MemoryShortage:
    """Why a build does not start: what is available and what must be, in bytes.

    A build behind an earlier one that waits for memory has the amounts of its own ask,
    and waits for that build even when they would let it start.
    """

    available: int
    required: int

    def describe(self) -> str:
        """Name the two amounts in one line."""
        return describe_amounts(self.as_fields())

    def as_fields(self) -> dict[str, int]:
        """Return the two amounts in MiB for a reply."""
        return {'available_mb': megabytes(self.available), 'required_mb': megabytes(self.required)}


def describe_amounts(amounts: Any) -> str:
    """Name the two amounts a record or a reply states (``available_mb``, ``required_mb``)."""
    stated = amounts if isinstance(amounts, dict) else {}
    return (
        f'available {stated.get("available_mb", "unknown")} MiB, '
        f'required more than {stated.get("required_mb", "unknown")} MiB'
    )


def started_at(build: MachineBuild) -> float | None:
    """Return when a running build started, in epoch seconds, or ``None`` when unknown."""
    since = build.record.get('acquired_at')
    if isinstance(since, bool) or not isinstance(since, (int, float)):
        return None
    return float(since)


def memory_shortage(
    build_id: str, arrival: float, builds: Iterable[MachineBuild], now: float, rule: MemoryRule
) -> MemoryShortage | None:
    """Return why memory keeps a waiting build from starting, or ``None`` when it does not.

    Args:
        build_id: The build that is asked about; its own entry in ``builds`` is ignored.
        arrival: When it asked to run, in epoch seconds.
        builds: The builds of the machine, running and waiting.
        now: The present time in epoch seconds.
        rule: The rule as :func:`memory_rule` returned it.
    """
    if not rule.in_effect or rule.reading is None:
        return None
    others = [build for build in builds if build.build_id != build_id]
    running = [build for build in others if build.running]
    ahead = sum(
        not build.running and build.record.get(WAITS_FOR_FIELD) == WAITS_FOR_MEMORY and build.arrival < arrival
        for build in others
    )
    if not running and not ahead:
        return None
    recent = sum(
        (started := started_at(build)) is not None and now - started < RECENT_START_SECONDS for build in running
    )
    required = rule.reserve * (1 + recent)
    if not ahead and rule.reading.available > required:
        return None
    return MemoryShortage(available=rule.reading.available, required=required)
