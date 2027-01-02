#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The submits a build server has answered, so that one that comes again is recognised.

A client whose answer was lost sends the same submit again, with the same id
(:data:`_build_server_handover.SUBMIT_ID_FIELD`). Its job may have ended by then, or be with
the next server. The server answers it with the job it got the first time: no second build is
started, and the job counts no second session.

The ids go to the next server in the handover. They are kept for
:data:`SUBMIT_MEMORY_SECONDS`, which is far longer than a client goes on trying. A client
that was paused can come later than that. Its submit states when it was sent the first time,
so the server refuses it instead of taking it for a new one.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any

from _build_server_handover import SUBMIT_FIRST_SENT_FIELD, SUBMIT_ID_FIELD

SUBMIT_MEMORY_SECONDS: float = 600.0
"""How long the server recognises a submit that comes again."""

_LONGEST_ID = 64


@dataclass(frozen=True)
class AnsweredSubmit:
    """One submit and the job it got.

    Attributes:
        submit_id: The id its client gave it.
        fingerprint: The fingerprint of the build it asked for.
        job_id: The job it got.
        attached: Whether that job was there before it.
        at: ``time.time()`` of the first answer.
    """

    submit_id: str
    fingerprint: str
    job_id: str
    attached: bool
    at: float


class AnsweredSubmits:
    """The submits this server or the one before it has answered."""

    def __init__(self) -> None:
        self._known: dict[str, AnsweredSubmit] = {}

    def find(self, request: dict[str, Any], fingerprint: str) -> AnsweredSubmit | None:
        """Return the first answer to this submit, or ``None`` for one that is new.

        An id that comes with another build is no submit that comes again.
        """
        known = self._known.get(_id_of(request))
        if known is None or not fingerprint or known.fingerprint != fingerprint or _is_old(known):
            return None
        return known

    def remember(self, request: dict[str, Any], fingerprint: str, job_id: str, attached: bool) -> None:
        """Remember the answer to a submit; one without a usable id cannot be recognised."""
        self._forget_old()
        submit_id = _id_of(request)
        if submit_id:
            self._known[submit_id] = AnsweredSubmit(submit_id, fingerprint, job_id, attached, time.time())

    def to_hand_over(self) -> list[dict[str, Any]]:
        """Return the submits for the handover to the next server."""
        self._forget_old()
        return [asdict(known) for known in self._known.values()]

    def take_over(self, rows: Any) -> None:
        """Take what :meth:`to_hand_over` of the server before this one gave; pass over any other row."""
        for row in rows if isinstance(rows, list) else []:
            try:
                known = AnsweredSubmit(**row)
                usable = all(isinstance(value, str) for value in (known.submit_id, known.fingerprint, known.job_id))
                if usable and not _is_old(known):
                    self._known[known.submit_id] = known
            except TypeError:
                continue

    def _forget_old(self) -> None:
        self._known = {submit_id: known for submit_id, known in self._known.items() if not _is_old(known)}


def _is_old(known: AnsweredSubmit) -> bool:
    return time.time() - known.at > SUBMIT_MEMORY_SECONDS


def may_be_forgotten(request: dict[str, Any]) -> bool:
    """Tell whether a submit that :meth:`AnsweredSubmits.find` does not know may have been answered.

    Ask only after ``find``. An answer is never older than the first sending, so every submit
    that this accepts would still be known if it had been answered. One that states no
    usable time comes from a client that does not state it, and is new.
    """
    sent = request.get(SUBMIT_FIRST_SENT_FIELD)
    if isinstance(sent, bool) or not isinstance(sent, (int, float)):
        return False
    return time.time() - sent > SUBMIT_MEMORY_SECONDS


def _id_of(request: dict[str, Any]) -> str:
    """Return the id of a submit request, or ``''`` for one that states none that can be used."""
    stated = request.get(SUBMIT_ID_FIELD)
    return stated if isinstance(stated, str) and len(stated) <= _LONGEST_ID else ''
