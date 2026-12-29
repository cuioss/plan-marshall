#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Job scheduler for the marshalld build server (slots, fairness, idempotency).

The scheduler decides WHICH accepted job runs NEXT and enforces three
properties the request demands:

* **Bounded concurrency** — at most ``max_slots`` jobs run at once. The cap is
  the MACHINE-GLOBAL ``build.queue.max_slots`` (default
  :data:`_machine_config.DEFAULT_MAX_SLOTS`, the machine-CPU cap), resolved by
  :func:`_machine_config.resolve_max_slots` from ``machine-config.json`` — it is
  NOT a per-repository ``marshal.json`` key, because the daemon serves every
  registered project on the host and one shared slot budget cannot take a
  different value per project. This is the daemon-side admission count; the
  actual cross-process slot is coordinated against the single machine-global
  ``build-queue.json`` by the build-execute routing seam (D5), which owns the
  shared reader/writer. The scheduler tracks the daemon's own admitted set so it
  never oversubscribes the budget it holds. The cap is re-pointable while the
  scheduler is live (:meth:`Scheduler.set_max_slots`), because the daemon
  re-resolves the machine-global value on every submit — an operator's ``config
  set`` therefore takes effect without restarting a daemon that may be serving
  other projects' builds. A re-point governs future ADMISSION only and never
  evicts a running job.
* **Per-project round-robin fairness** — when several projects contend for the
  slot budget, admission rotates across projects rather than draining one
  project's queue before serving another. Within a project, order is FIFO.
* **One job per directory** — two jobs whose own working directory is the same
  are never admitted at once, because two builds of one worktree write the same
  ``target/``. The serialisation key is the job's directory, NOT the fairness
  key: the main checkout and each of its worktrees are separate directories even
  though they share one registered ``project_root``. A job blocked on its
  directory is skipped in favour of the next job for a free directory, so it
  never blocks another directory's job queued behind it.
* **A build that runs alone** — a job called with ``--no-parallel`` starts only when
  no other build of the machine runs, and no job that arrived later starts before it.
  The rule is :func:`_build_directory_state.lone_block`, applied to this scheduler's
  own jobs and to the builds outside it that the caller names; it changes no order
  while no such build exists.
* **Idempotent submit** — an identical concurrent submit (same
  ``plan_id + notation + args + tree`` fingerprint) ATTACHES to the existing
  in-flight job and returns its id, instead of double-running the build.

The scheduler is a pure in-memory data structure with no I/O, so its fairness
and idempotency are fully unit-testable without a daemon, a socket, or a real
subprocess.

Usage:
    from _marshalld_scheduler import Scheduler

    scheduler = Scheduler(max_slots=5)
    result = scheduler.submit(job_spec, project_root)
    if result.attached:
        ...  # identical in-flight job — reuse result.job_id
    entry = scheduler.admit_next()   # None when no slot / no queued job
    scheduler.complete(entry.job_id)
"""

from __future__ import annotations

import time
import uuid
from collections import deque
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field, replace
from typing import Any

from _build_directory_state import MachineBuild, lone_block
from _build_server_protocol import describe_command
from _machine_config import DEFAULT_MAX_SLOTS


@dataclass
class JobEntry:
    """A scheduled job's bookkeeping record.

    Attributes:
        job_id: Unique per submit (a fresh uuid; identical resubmits attach to
            the original id instead of minting a new one).
        fingerprint: The idempotent-submit fingerprint.
        project_root: The registered canonical root (the fairness key).
        plan_id: The submitting plan id.
        spec: The job spec dict.
        directory: The job's own working directory (the serialisation key) —
            the canonicalised ``spec.project_path``. Distinct worktrees of one
            checkout share a ``project_root`` but never a ``directory``, which
            is why admission keys on this rather than on the fairness key.
        enqueued_at: ``time.monotonic()`` when the job entered the queue, so a
            queued client can be told how long it has been waiting.
        admitted_at: ``time.monotonic()`` when the scheduler admitted the job, or
            ``0.0`` while it is still queued. The WAIT a build paid is
            ``admitted_at - enqueued_at``; measuring from ``enqueued_at`` to NOW
            would report a job's total age and call it waiting time.
        no_parallel: Whether the job runs alone on the machine.
        arrival: ``time.time()`` when the job was submitted — its place among the
            builds of the machine, which the monotonic stamps of one process cannot
            give.
    """

    job_id: str
    fingerprint: str
    project_root: str
    plan_id: str
    spec: dict[str, Any] = field(default_factory=dict)
    directory: str = ''
    enqueued_at: float = 0.0
    admitted_at: float = 0.0
    no_parallel: bool = False
    arrival: float = 0.0

    def as_build(self) -> MachineBuild:
        """Return the job as one of the machine's builds.

        The record of an admitted job states when it was admitted (``acquired_at``, in
        epoch seconds), as its record in the queue file does.
        """
        running = self.admitted_at > 0
        since = {'acquired_at': time.time() - (time.monotonic() - self.admitted_at)} if running else {}
        return MachineBuild(
            build_id=self.job_id,
            directory=self.directory,
            running=running,
            no_parallel=self.no_parallel,
            arrival=self.arrival,
            record={'job_id': self.job_id, 'plan_id': self.plan_id, **since},
        )


@dataclass
class SubmitResult:
    """Outcome of :meth:`Scheduler.submit`.

    Attributes:
        job_id: The job id to wait on (a fresh id, or the attached-to id).
        attached: ``True`` when an identical in-flight job already existed and
            this submit attached to it instead of enqueuing a new job.
    """

    job_id: str
    attached: bool


class Scheduler:
    """In-memory admission scheduler with fairness and idempotent attach."""

    def __init__(self, max_slots: int = DEFAULT_MAX_SLOTS) -> None:
        """Initialise the scheduler.

        Args:
            max_slots: Maximum concurrently-running jobs (>= 1).
        """
        # Through set_max_slots() so the >= 1 floor is applied in exactly ONE
        # place: the cap arrives here at startup and there on every re-resolve,
        # and two copies of the clamp are two chances for the doors to disagree
        # about what the lowest legal cap is.
        self._max_slots = 1
        self.set_max_slots(max_slots)
        self._queues: dict[str, deque[JobEntry]] = {}
        self._order: list[str] = []
        self._rotation = 0
        self._running: dict[str, JobEntry] = {}
        self._by_fingerprint: dict[str, str] = {}

    # -- introspection -----------------------------------------------------

    @property
    def max_slots(self) -> int:
        """Return the concurrency cap."""
        return self._max_slots

    @property
    def running_count(self) -> int:
        """Return the number of currently-running jobs."""
        return len(self._running)

    @property
    def queued_count(self) -> int:
        """Return the total number of queued (not-yet-admitted) jobs."""
        return sum(len(q) for q in self._queues.values())

    def available_slots(self) -> int:
        """Return how many more jobs may be admitted right now."""
        return max(0, self._max_slots - len(self._running))

    def has_job(self, fingerprint: str) -> bool:
        """Return whether a job with ``fingerprint`` is queued or running."""
        return fingerprint in self._by_fingerprint

    # -- mutation ----------------------------------------------------------

    def set_max_slots(self, max_slots: int) -> int:
        """Re-point the concurrency cap at a newly-resolved value.

        The cap is machine-global state an operator can change under a running
        daemon (``manage_build_server config set``), and the daemon re-resolves it
        per submit — so the scheduler must be able to take a new cap without being
        rebuilt, which would discard its queues, its running set, and the
        idempotency fingerprints of jobs already in flight.

        Applies to ADMISSION only, never retroactively to running jobs. LOWERING
        the cap below the current running count therefore does not cancel or evict
        anything: :meth:`available_slots` already floors at ``0``, so the
        scheduler simply admits nothing new until enough jobs complete to bring
        the running count back under the new cap. Killing a build an operator
        never asked to kill would be a far worse answer to "the cap went down"
        than waiting is.

        Args:
            max_slots: The newly-resolved cap. Clamped to ``>= 1`` on the same
                floor the constructor applies — one shared clamp, so a caller
                cannot reach a zero cap through this door that the constructor
                would have rejected, and a cap of ``0`` can never wedge the
                daemon into admitting nothing forever.

        Returns:
            The cap now in effect (post-clamp), so a caller reports what was
            applied rather than what it asked for.
        """
        self._max_slots = max(1, int(max_slots))
        return self._max_slots

    def submit(self, job_spec: Any, project_root: str, directory: str | None = None) -> SubmitResult:
        """Enqueue a job, or attach to an identical in-flight one.

        Args:
            job_spec: A :class:`_build_server_protocol.JobSpec` (needs
                ``fingerprint``, ``plan_id``, and a ``to_dict`` method).
            project_root: The registered canonical root (fairness key).
            directory: The job's own working directory — the serialisation
                key. The DAEMON passes the canonicalised ``spec.project_path``
                (it owns the resolution, so two spellings of one worktree are
                one key); left unset, it is read from the spec's own
                ``project_path``, which keeps this module free of path I/O.

        Returns:
            A :class:`SubmitResult`; ``attached=True`` when an identical job was
            already in flight.
        """
        fingerprint = getattr(job_spec, 'fingerprint', '') or ''
        if fingerprint and fingerprint in self._by_fingerprint:
            return SubmitResult(job_id=self._by_fingerprint[fingerprint], attached=True)

        job_id = uuid.uuid4().hex
        spec_dict = job_spec.to_dict() if hasattr(job_spec, 'to_dict') else dict(job_spec)
        entry = JobEntry(
            job_id=job_id,
            fingerprint=fingerprint,
            project_root=project_root,
            plan_id=getattr(job_spec, 'plan_id', '') or '',
            spec=spec_dict,
            directory=directory if directory is not None else str(spec_dict.get('project_path', '')),
            enqueued_at=time.monotonic(),
            no_parallel=describe_command(spec_dict.get('command')).no_parallel,
            arrival=time.time(),
        )
        self._enqueue(entry)
        return SubmitResult(job_id=job_id, attached=False)

    def _enqueue(self, entry: JobEntry) -> None:
        """Put a job at the end of its project's queue and remember its fingerprint."""
        if entry.project_root not in self._queues:
            self._queues[entry.project_root] = deque()
            self._order.append(entry.project_root)
        self._queues[entry.project_root].append(entry)
        if entry.fingerprint:
            self._by_fingerprint[entry.fingerprint] = entry.job_id

    # -- a queue that moves to another server ------------------------------

    def queued(self) -> list[JobEntry]:
        """Return the queued jobs, by project in rotation order and in their order within it."""
        return [entry for project in self._order for entry in self._queues.get(project, ())]

    def project_order(self) -> list[str]:
        """Return the projects in the order the rotation passes them."""
        return list(self._order)

    def next_project(self) -> str:
        """Return the project with queued jobs whose turn is next, or ``''`` without one."""
        for offset in range(len(self._order)):
            project = self._order[(self._rotation + offset) % len(self._order)]
            if self._queues.get(project):
                return project
        return ''

    def restore(
        self,
        job_id: str,
        spec: dict[str, Any],
        project_root: str,
        directory: str,
        arrival: float,
        waited: float = 0.0,
    ) -> bool:
        """Queue a job that another server accepted, under the id and arrival it has.

        The caller restores the jobs in the order :meth:`queued` gave them, which keeps
        the order within each project, and then calls :meth:`restore_rotation`.

        Args:
            job_id: The id the job was accepted under.
            spec: The stored job spec.
            project_root: The registered canonical root (fairness key).
            directory: The job's own working directory (serialisation key).
            arrival: ``time.time()`` of the original submit.
            waited: Seconds the job has been queued so far.

        Returns:
            ``False`` when a job with this id or this fingerprint is already here: no job
            is queued twice.
        """
        fingerprint = str(spec.get('fingerprint') or '')
        if self.entry(job_id) is not None or (fingerprint and fingerprint in self._by_fingerprint):
            return False
        self._enqueue(
            JobEntry(
                job_id=job_id,
                fingerprint=fingerprint,
                project_root=project_root,
                plan_id=str(spec.get('plan_id') or ''),
                spec=dict(spec),
                directory=directory,
                enqueued_at=time.monotonic() - max(0.0, waited),
                no_parallel=describe_command(spec.get('command')).no_parallel,
                arrival=arrival,
            )
        )
        return True

    def restore_rotation(self, order: Iterable[str], next_project: str) -> None:
        """Put the projects in the order another server passed them and name whose turn it is.

        A project without a queue here is left out, and one the order does not name keeps
        its place behind the named ones. The turn of a project that is left out goes to the
        next one in the order.
        """
        passed = list(dict.fromkeys(order))
        turn = passed.index(next_project) if next_project in passed else 0
        named = [project for project in passed if project in self._queues]
        self._order = [*named, *(project for project in self._order if project not in named)]
        first = next((project for project in [*passed[turn:], *passed[:turn]] if project in self._queues), '')
        self._rotation = self._order.index(first) if first else 0

    def withdraw(self, job_id: str) -> JobEntry | None:
        """Take one queued job out of its queue and free its fingerprint.

        Returns:
            The withdrawn entry, or ``None`` when no queued job has this id.
        """
        for queue in self._queues.values():
            for entry in queue:
                if entry.job_id == job_id:
                    queue.remove(entry)
                    if entry.fingerprint and self._by_fingerprint.get(entry.fingerprint) == job_id:
                        del self._by_fingerprint[entry.fingerprint]
                    return entry
        return None

    def admit_next(
        self,
        busy_directories: Collection[str] = (),
        others: Collection[MachineBuild] = (),
        held: Collection[str] = (),
    ) -> JobEntry | None:
        """Admit and return the next admissible job, or ``None``.

        Returns ``None`` when no slot is free, no job is queued, or every queued
        job belongs to a directory that is already busy or is held back by the
        run-alone rule. Selection rotates
        across projects (round-robin), FIFO within a project, and — within one
        project — the first job whose DIRECTORY is free, so a job blocked on its
        directory never holds up a job for another directory queued behind it
        (no head-of-line blocking). Two jobs of one directory share the same
        admissibility, so skipping to the next admissible job keeps them in FIFO
        order. The run-alone rule is the one exception: it can hold back the
        first of the two and not the second.

        Args:
            busy_directories: Directories held by something OUTSIDE this
                scheduler — today, an in-process build holding the
                per-directory lock (D3). Admitting a job for such a directory
                would spend a machine-global slot on a child that would then
                wait on the directory anyway, so it is skipped exactly like a
                directory this scheduler is already running a job for.
            others: The builds of the machine that are not this scheduler's jobs,
                running and waiting, for the run-alone rule.
            held: The ids of the queued jobs that must not start now, whatever else
                is free: the jobs a server keeps for the one that replaces it. A held
                job keeps its place and holds back no other job (:meth:`_rivals`).
        """
        found = self._next_admissible(busy_directories, others, held)
        if found is None:
            return None
        idx, entry = found
        self._queues[self._order[idx]].remove(entry)
        # Advance rotation PAST the served project so the next admit
        # starts at the following project (true round-robin).
        self._rotation = (idx + 1) % len(self._order)
        entry.admitted_at = time.monotonic()
        self._running[entry.job_id] = entry
        return entry

    def has_admissible(
        self,
        busy_directories: Collection[str] = (),
        others: Collection[MachineBuild] = (),
        held: Collection[str] = (),
    ) -> bool:
        """Return whether :meth:`admit_next` would admit a job, without admitting it."""
        return self._next_admissible(busy_directories, others, held) is not None

    def peek_next(
        self,
        busy_directories: Collection[str] = (),
        others: Collection[MachineBuild] = (),
        held: Collection[str] = (),
    ) -> JobEntry | None:
        """Return the job :meth:`admit_next` would admit, without admitting it, or ``None``.

        For a caller with a rule of its own to ask before the job starts: a job it does
        not admit keeps its place, and no later job is offered in its stead.
        """
        found = self._next_admissible(busy_directories, others, held)
        return None if found is None else found[1]

    def _next_admissible(
        self, busy_directories: Collection[str], others: Collection[MachineBuild], held: Collection[str] = ()
    ) -> tuple[int, JobEntry] | None:
        """Return the job to admit next with the position of its project, or ``None``."""
        if self.available_slots() == 0:
            return None
        busy = set(busy_directories) | self._running_directories()
        builds = self._rivals(others, held)
        for offset in range(len(self._order)):
            idx = (self._rotation + offset) % len(self._order)
            for entry in self._queues.get(self._order[idx], ()):
                if entry.job_id in held:
                    continue
                if entry.directory not in busy and lone_block(entry.as_build(), builds) is None:
                    return idx, entry
        return None

    def _rivals(self, others: Iterable[MachineBuild], held: Collection[str]) -> list[MachineBuild]:
        """Return the builds the run-alone rule compares a job with that is not held.

        While jobs are held, only what runs or what must start before them counts. A held
        job starts when the jobs that are not held have ended, so none of those may wait
        for it. A build outside this scheduler that waits may itself wait for a held job,
        and is left out for the same reason.
        """
        own = [entry.as_build() for entry in self.entries() if entry.job_id not in held]
        return [*(build for build in others if build.running or not held), *own]

    def copy(self) -> Scheduler:
        """Return an independent scheduler in the same state, for a caller that looks ahead.

        What is admitted or completed in the copy changes nothing here.
        """
        twin = Scheduler(self._max_slots)
        twin._queues = {project: deque(map(replace, queue)) for project, queue in self._queues.items()}
        twin._order = list(self._order)
        twin._rotation = self._rotation
        twin._running = {job_id: replace(entry) for job_id, entry in self._running.items()}
        twin._by_fingerprint = dict(self._by_fingerprint)
        return twin

    def entries(self) -> list[JobEntry]:
        """Return the running jobs in admission order, then the queued ones by project."""
        return [*self._running.values(), *(entry for queue in self._queues.values() for entry in queue)]

    def lone_blocker(
        self, job_id: str, others: Iterable[MachineBuild] = (), held: Collection[str] = ()
    ) -> MachineBuild | None:
        """Return the build the run-alone rule makes a queued job wait for, or ``None``.

        A job that is itself ``held`` keeps its place among all builds.
        """
        entry = self.entry(job_id)
        if entry is None or entry.admitted_at:
            return None
        return lone_block(entry.as_build(), self._rivals(others, () if job_id in held else held))

    # -- directory queries (what a waiting client is told) -----------------

    def _running_directories(self) -> set[str]:
        """Return the directories this scheduler is running a job for."""
        return {entry.directory for entry in self._running.values()}

    def running_in_directory(self, directory: str) -> str:
        """Return the id of the job running in ``directory``, or ``''``.

        This is the daemon-side answer to two questions at once: ``queued_behind``
        on a submit, and ``waiting_on`` for a job queued in the same directory.
        """
        for entry in self._running.values():
            if entry.directory == directory:
                return entry.job_id
        return ''

    def entry(self, job_id: str) -> JobEntry | None:
        """Return the record of ``job_id``, running or queued, or ``None``."""
        running = self._running.get(job_id)
        if running is not None:
            return running
        return next((entry for queue in self._queues.values() for entry in queue if entry.job_id == job_id), None)

    def directory_of(self, job_id: str) -> str:
        """Return the recorded directory of ``job_id``, running or queued, or ``''``."""
        entry = self.entry(job_id)
        return entry.directory if entry is not None else ''

    def queued_seconds(self, job_id: str) -> int:
        """Return how many whole seconds ``job_id`` WAITED, or ``0``.

        The wait is ``admitted_at - enqueued_at`` for an admitted job — the time
        it spent queued, not its total age. A job still queued reports the wait
        so far. Once a job has been running for an hour, its ``queued_seconds``
        must not keep growing with it: ``elapsed`` is the field that measures
        running time, and conflating the two is what this distinct stamp prevents.
        """
        entry = self.entry(job_id)
        if entry is None:
            return 0
        end = entry.admitted_at or time.monotonic()
        return max(0, int(end - entry.enqueued_at))

    def complete(self, job_id: str) -> JobEntry | None:
        """Mark a running job finished, freeing its slot and fingerprint.

        Args:
            job_id: The job id that finished.

        Returns:
            The completed entry, or ``None`` when the id was not running.
        """
        entry = self._running.pop(job_id, None)
        if entry is None:
            return None
        if entry.fingerprint and self._by_fingerprint.get(entry.fingerprint) == job_id:
            del self._by_fingerprint[entry.fingerprint]
        return entry

    def detach(self, job_id: str) -> None:
        """Free the fingerprint of a job that is being ended, so that no submit joins it.

        The job keeps its slot and its directory until it has ended; an identical
        submit meanwhile is a job of its own, queued behind it.
        """
        entry = self.entry(job_id)
        if entry is not None and entry.fingerprint and self._by_fingerprint.get(entry.fingerprint) == job_id:
            del self._by_fingerprint[entry.fingerprint]

    def withdraw_queued(self) -> list[JobEntry]:
        """Take every queued job out of the queues and free its fingerprint.

        For a daemon that stops: a withdrawn job is never admitted. The running jobs stay.

        Returns:
            The withdrawn entries, by project and in their order within it.
        """
        withdrawn = [entry for queue in self._queues.values() for entry in queue]
        for queue in self._queues.values():
            queue.clear()
        for entry in withdrawn:
            if entry.fingerprint and self._by_fingerprint.get(entry.fingerprint) == entry.job_id:
                del self._by_fingerprint[entry.fingerprint]
        return withdrawn
