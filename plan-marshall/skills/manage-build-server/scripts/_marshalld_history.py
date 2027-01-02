#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""How long a build took before: the daemon's per-command duration history.

One file, ``~/.plan-marshall/marshalld/build-history.json``, holds the durations
of successful builds. A build is identified by its build tool's notation, the
canonical root of its repository and its command arguments, so every worktree of
one repository shares one history. A build that names a working directory or an
environment is a build of its own: the directory and a digest of the environment
are a fourth part of its key, so the same script in two packages has two
histories and no value of a variable is stored. The estimate is the median of the
recent samples, which one unusually slow run does not move.

The file is separate from the job records of :mod:`_marshalld_journal`, so
removing old records does not remove the history. It is bounded in keys and in
samples per key.

The history is filled once from the job records that exist when it is first
used. :func:`samples_from_records` reads them, which can be many thousand files,
so the daemon runs it in a worker thread and hands the result to
:meth:`BuildHistory.merge_records`.

No method raises for a file that cannot be read or written: a build must not
fail because its duration could not be estimated.

Usage:
    from _marshalld_history import BuildHistory

    history = BuildHistory()
    history.record(notation, canonical_root, arguments, 42.0)
    estimate = history.estimate(notation, canonical_root, arguments)
    if estimate is not None:
        print(estimate.seconds, estimate.samples)
"""

from __future__ import annotations

import json
import os
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from _build_server_protocol import STATUS_SUCCESS, describe_command
from file_ops import atomic_write_file
from marketplace_paths import ensure_home_root, home_root

HISTORY_FILENAME = 'build-history.json'
"""Name of the history file under the marshalld state directory."""

MAX_SAMPLES_PER_KEY = 20
"""Number of recent durations kept for one build, which the median is taken over."""

MAX_KEYS = 500
"""Number of builds kept. The build whose last sample is oldest is dropped first."""

_FILE_MODE = 0o600
_DIR_MODE = 0o700

_Sample = tuple[float, float]
"""``(finished_at_epoch, duration_seconds)``."""


@dataclass(frozen=True)
class Estimate:
    """The expected duration of a build and the number of runs it rests on."""

    seconds: float
    samples: int


def _number(value: Any) -> float | None:
    """Return ``value`` as a float, or ``None`` when it is not a finite positive number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if 0 < number < float('inf') else None


def seconds_built(result: dict[str, Any]) -> Any:
    """Return what the build of a successful job took, from the job's result.

    The job lasts longer than its build when its child waits for the directory or a slot,
    so what the build itself took counts where the result states it. A build that took
    less than a second counts as one second.
    """
    measured = result.get('build_seconds')
    return max(measured, 1) if isinstance(measured, int) else result.get('duration_seconds')


def _key(notation: str, canonical_root: str, arguments: str, variant: str = '') -> str:
    """Return the history key; a JSON list, so no part can run into the next one.

    The variant (:attr:`CommandDescription.variant`) is a fourth part of the list,
    and a build without one has the list of three parts.
    """
    parts = [notation, canonical_root, arguments, *([variant] if variant else [])]
    return json.dumps(parts, ensure_ascii=False)


class BuildHistory:
    """Durations of successful builds, kept in memory and written through to disk.

    The daemon is the only writer. The file is read once, on first use, so that a
    request reads no file to estimate a build.
    """

    def __init__(self, max_samples: int = MAX_SAMPLES_PER_KEY, max_keys: int = MAX_KEYS) -> None:
        """Initialise the history for the current home root.

        Args:
            max_samples: Number of recent durations kept for one build.
            max_keys: Number of builds kept.
        """
        self._path = home_root() / 'marshalld' / HISTORY_FILENAME
        self._max_samples = max_samples
        self._max_keys = max_keys
        self._builds: dict[str, list[_Sample]] | None = None
        self._records_merged = False
        self._save_error = ''

    @property
    def save_error(self) -> str:
        """Return why the last write of the file failed, or the empty string when it did not."""
        return self._save_error

    @property
    def path(self) -> Path:
        """Return the path of the history file."""
        return self._path

    @property
    def records_merged(self) -> bool:
        """Return whether the durations of the existing job records are in the history."""
        self._load()
        return self._records_merged

    def estimate(self, notation: str, canonical_root: str, arguments: str, variant: str = '') -> Estimate | None:
        """Return the expected duration of a build, or ``None`` without a sample.

        Args:
            notation: The executor notation of the build tool.
            canonical_root: The canonical root of the repository.
            arguments: The command arguments of the build.
            variant: The working directory and environment digest of the build.
        """
        samples = self._load().get(_key(notation, canonical_root, arguments, variant))
        if not samples:
            return None
        return Estimate(seconds=statistics.median(seconds for _, seconds in samples), samples=len(samples))

    def record(self, notation: str, canonical_root: str, arguments: str, seconds: Any, variant: str = '') -> bool:
        """Add the duration of one successful run.

        Args:
            notation: The executor notation of the build tool.
            canonical_root: The canonical root of the repository.
            arguments: The command arguments of the build.
            seconds: The duration. Anything but a positive number is no measurement
                and is not recorded.
            variant: The working directory and environment digest of the build.

        Returns:
            Whether the duration was recorded.
        """
        duration = _number(seconds)
        if duration is None:
            return False
        builds = self._load()
        builds.setdefault(_key(notation, canonical_root, arguments, variant), []).append((time.time(), duration))
        self._save()
        return True

    def merge_records(self, found: dict[str, list[_Sample]], before: float) -> None:
        """Add the durations found in the job records, once.

        A sample this history already holds from before ``before`` came from a run
        that has a job record too, so the record replaces it. Merging again after an
        interrupted first attempt therefore counts no run twice.

        Args:
            found: The result of :func:`samples_from_records`.
            before: The end of the period the records were read for, in epoch seconds.
        """
        builds = self._load()
        for key in {*found, *builds}:
            recent = [sample for sample in builds.get(key, []) if sample[0] >= before]
            builds[key] = found.get(key, []) + recent
        self._records_merged = True
        self._save()

    def _load(self) -> dict[str, list[_Sample]]:
        if self._builds is None:
            self._builds, self._records_merged = self._read()
        return self._builds

    def _read(self) -> tuple[dict[str, list[_Sample]], bool]:
        try:
            data = json.loads(self._path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}, False
        stored = data.get('builds') if isinstance(data, dict) else None
        if not isinstance(stored, dict):
            return {}, False
        builds: dict[str, list[_Sample]] = {}
        for key, rows in stored.items():
            samples: list[_Sample] = []
            for row in rows if isinstance(rows, list) else []:
                if isinstance(row, list) and len(row) == 2:
                    finished, seconds = _number(row[0]), _number(row[1])
                    if finished is not None and seconds is not None:
                        samples.append((finished, seconds))
            if samples:
                builds[key] = samples
        return builds, data.get('records_merged') is True

    def _save(self) -> None:
        kept = {key: sorted(samples)[-self._max_samples :] for key, samples in self._load().items() if samples}
        newest = sorted(kept, key=lambda key: kept[key][-1][0])[-self._max_keys :]
        self._builds = {key: kept[key] for key in newest}
        payload = {'records_merged': self._records_merged, 'builds': self._builds}
        try:
            ensure_home_root()
            self._path.parent.mkdir(mode=_DIR_MODE, parents=True, exist_ok=True)
            atomic_write_file(self._path, json.dumps(payload, ensure_ascii=False))
            os.chmod(self._path, _FILE_MODE)
        except OSError as exc:
            # The samples stay in memory and the next record writes them again.
            self._save_error = f'{type(exc).__name__}: {exc}'
        else:
            self._save_error = ''


def samples_from_records(
    directory: Path, canonical_root_of: Callable[[str], str], before: float
) -> dict[str, list[_Sample]]:
    """Read the durations of the successful runs that have a job record.

    Reads every record in ``directory``, so it is never called to answer a request.

    Args:
        directory: The journal directory.
        canonical_root_of: Maps a job's project path to the canonical root of its
            repository, or to the empty string for a path of no known repository.
        before: Records finished at or after this time, in epoch seconds, are left
            out; the daemon records those runs itself.

    Returns:
        The samples per history key.
    """
    found: dict[str, list[_Sample]] = {}
    roots: dict[str, str] = {}
    for path in directory.glob('*.json'):
        try:
            entry = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if not isinstance(entry, dict) or entry.get('status') != STATUS_SUCCESS:
            continue
        spec, result = entry.get('spec'), entry.get('result')
        if not isinstance(spec, dict) or not isinstance(result, dict):
            continue
        finished, seconds = _number(entry.get('updated_epoch')), _number(seconds_built(result))
        if finished is None or seconds is None or finished >= before:
            continue
        project_path = str(spec.get('project_path', ''))
        if project_path not in roots:
            roots[project_path] = canonical_root_of(project_path)
        if roots[project_path]:
            build = describe_command(spec.get('command'))
            key = _key(build.notation, roots[project_path], build.arguments, build.variant)
            found.setdefault(key, []).append((finished, seconds))
    return found
