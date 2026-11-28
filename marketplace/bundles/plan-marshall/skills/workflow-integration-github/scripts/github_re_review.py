#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""GitHub bot_kind-keyed re-review strategy registry.

Closes the post-merge re-review gap: when a HEAD-advancing branch operation in
phase-6-finalize (branch-cleanup rebase/force-push, or a phase-5 loop-back fix
commit) leaves new commits unreviewed by automated bots, this registry requests
a fresh bot review for the new HEAD and polls until a review lands for it.

The registry is ``bot_kind``-keyed with a strict two-method contract — no
speculative extensibility:

    request_fresh_review(pr_number, push_time) -> trigger_time
    await_fresh_review(pr_number, head_sha, trigger_time) -> envelope

Data-not-code: there is ONE generic strategy, parameterized by the per-bot
trigger comment loaded from the registry (``bot_registry.trigger_comment``).
``request_fresh_review`` posts that bot's explicit trigger comment and returns
the comment-post time; the trigger comment is the only thing that varies between
bots, and it is data (each bot's ``trigger_comment`` in
``automatic-review/standards/{bot_kind}.md``), not a per-bot subclass. The
explicit comment is the reliable trigger for the new HEAD — a bot's incremental
auto-review on push can be debounced or skipped on a force-push and does not
auto-fire at all for some bots.

``await_fresh_review`` is identical for every bot and is satisfied by EITHER of
two completion signals, checked in that order of strength:

1. A **review** authored by the awaited ``bot_kind`` whose reviewed-commit
   evidence REFERENCES ``head_sha`` AND whose ``submittedAt > trigger_time``.
   The author gate is the one signal 2 applies: every bot reviewing the same head
   names the same SHA, so the SHA alone never says WHOSE review it is, and another
   bot's review never ends a wait for this one. Preferred, and reported as
   ``matched_signal: review`` with ``head_sha_verified: true``. The reference is
   recognised wherever the evidence carries the SHA — as a bare token, or embedded
   in a commit URL — and compared for equality either way, so a differing commit
   still fails to verify. Comparing the whole field for string equality instead
   recognised only the bare shape, dropped a URL-shaped review onto signal 2, and
   published ``head_sha_verified: false`` for a HEAD the bot HAD reviewed.
2. An **issue comment** authored by the awaited ``bot_kind`` whose later of
   ``updated_at`` / ``created_at`` post-dates ``trigger_time`` and which, for a
   bot declaring an ``issue_comment`` verdict marker, carries that marker (see
   "A comment without the bot's verdict marker is not an answer" below). Reported as
   ``matched_signal: issue_comment``, with ``head_sha_verified`` decided by the
   SAME :func:`_references_head_sha` predicate the review path uses, run over the
   comment BODY.

   ⛔ **The retired claim — that this signal never names the commit it reviewed —
   was a premise, not an observation, and it is false for a bot whose declared
   publish shape is a comment that names the commit INSIDE it**, as a
   ``…/commit/{sha}`` permalink: the exact URL-embedded form
   :func:`_references_head_sha` already recognises on the review path. Hard-coding
   ``false`` here meant the matcher never inspected the body, so a correct
   re-review published in that shape reported ``matched: true`` /
   ``head_sha_verified: false`` — which both consumers route as an
   incremental-review DECLINE. That member is blocking and its only remedy is a
   recorded merge authorization over the decline — a REQUIRED bot is mandatory and
   is never demoted to ``optional_bots`` — so a REQUIRED bot in this shape could
   never verify while the pipeline still had no answer but a waiver.

   A comment that references the awaited HEAD therefore reports
   ``head_sha_verified: true``; one that does not still reports ``false``, which is
   the genuine decline. The signal ORDER is unchanged — a review still wins when
   both are present — because a review object remains the stronger artifact even
   when a comment verifies the same commit.

   When SEVERAL of the bot's comments are eligible, the one whose body names
   ``head_sha`` is SELECTED over one that names no commit. Returning the first
   eligible comment outright let an earlier comment naming no commit hide a later
   one naming the current HEAD, so the envelope published
   ``head_sha_verified: false`` for a review that DID verify it — the same
   manufactured decline the review arm's reference recogniser exists to prevent,
   one arm over.

BOTH discriminators additionally reject a **refusal notice** — a comment or a
review body a bot posts to say it could NOT review — running the same
refusal-recognition STACK the producer applies, arm for arm: the awaited bot's
registry ``refusal_patterns`` (case-insensitive substring containment), the
structural ``_is_rate_limit_notice`` for an unknown/unregistered bot or a
notice-shaped phrasing not yet captured as data, and the enumerative
``_is_unrecognised_refusal`` for a body no earlier arm could read.
``_github_pr.REFUSAL_LAYERS`` is the single place those arms are named, and the
list is open — a further arm is added there rather than by correcting a count
here. A refusal is the bot talking about itself, never evidence that the new HEAD
was reviewed, and that holds however weakly it was recognized.

The enumerative arm is what closes the path's worst failure: a reworded refusal
that no earlier arm recognised reaches ``_match_review``, which admits any body
that is "not a refusal notice" — so the envelope would report
``head_sha_verified: true`` for a HEAD the bot had declined to review. It is also
fail-safe by construction: with no derived threshold the arm never fires and no
verdict moves.

The registry arm reads ``refusal_patterns``, never ``ignore_patterns`` — the
latter names sections of a *successful* review, so reading it here would report a
bot that reviewed fine as having declined.

**A rejected refusal is RECORDED, never silently dropped.** Both discriminators
append every refusal the REFUSAL TEST REACHES to a per-poll accumulator, and the
envelope surfaces it: ``refusal_detected`` (bool), ``refusal_class`` (the awaited bot's
registry ``rate_limit_class`` — ``awaitable_window`` / ``hard_quota`` /
``unknown`` — displaced to ``unknown`` when ANY detected refusal had to be caught by
the enumerative arm, because an unread notice supports no claim about its own
awaitability and the completeness site applies the same per-bot override; see
:func:`_resolve_refusal_class`), ``refusal_eta`` (the reset time the notice itself stated, parsed
through the bot's registry ``rate_limit_eta_patterns``), ``refusal_eta_seconds`` (that
reset time as whole seconds) with ``refusal_eta_extracted`` (``false`` when no reset
time could be read), and ``refusals`` (one
record per detected refusal carrying its source, detecting layer, awaited
``bot_kind``, ETA with its seconds and extracted fields, the refusal ``cause``, the stated size ``cap``, the
``condition`` the reply reports, and a truncated body excerpt — see :meth:`_ReReviewStrategy._refusal_record` for the
authoritative per-member contract). The refusal still does NOT
count as a completed review — ``matched`` is unaffected — so the record is what
lets the caller distinguish "the bot refused, and here is the recovery this arms"
from "the bot never responded", which a bare ``matched: false`` /
``timed_out: true`` cannot.

Accepted tradeoff: a genuine review or comment whose body happens to quote a
``refusal_patterns`` substring is skipped — deliberate, because a truthful
non-match is recoverable, whereas a false ``head_sha_verified: true`` silently
asserts review coverage that never happened. A skip the refusal test reaches is
recorded in ``refusals`` rather than swallowed; one a gate ahead of that test drops —
authorship, the head reference, or the trigger time — is skipped with no record.

**An ACKNOWLEDGMENT is not an answer.** A bot may reply to its trigger with a
comment that only confirms the command was received — CodeRabbit's "Review
triggered", edited in place to "Review finished". It is authored by the awaited
bot and post-dates the trigger, so it satisfied every eligibility gate of the
comment discriminator while naming no commit, and the await ended on it as
``matched: true`` / ``head_sha_verified: false`` — a decline the bot never made.
:meth:`_ReReviewStrategy._match_bot_comment` therefore classifies a comment
carrying one of the bot's registry ``acknowledgment_patterns`` — compared
case-insensitively, so "Full review triggered." meets the "Review triggered"
literal — (:func:`is_acknowledgment_comment`) as ``acknowledged``: it is never returned as
the match, the poll continues, and the envelope reports it as ``acknowledged`` /
``acknowledgments`` so a timeout after an acknowledgment is distinguishable from
a bot that never responded at all. A refusal the stack can READ still outranks
it; the class displaces only the enumerative arm, which would otherwise read the
short anchor-less acknowledgment as a refusal nobody could read.

**A comment without one of the bot's finished-review markers is not an answer.** A bot
that declares ``issue_comment`` markers in its registry
``participation_evidence_markers`` publishes its finished review inside one of them —
CodeRabbit wraps it in ``<!-- recent_review_start -->``, or in the current
``final_review_risk_coverage`` artifact. The same comment without any of them is a
review that has not finished: the walkthrough, or the summary CodeRabbit edits to its
in-progress state while a review runs. That in-progress summary names the head SHA as
the end of the range under review, so it would otherwise be eligible, verify the
head, and end the wait as ``head_sha_verified: true`` on a review still running.
:meth:`_ReReviewStrategy._match_bot_comment` therefore admits a comment of such a
bot only when its body carries one of the declared literals, read through the
production parser: a coverage-marker literal inside a closed fence (a quote) or
after an unterminated fence (unreadable) is not admitted. The gate runs after the
refusal stack and the acknowledgment test, so a marker-less refusal is still recorded;
a marker-less comment neither of them classified is skipped without a record. This
is the gate the producer
already applies to participation credit (``bot_registry.participation_evidence_markers_for``),
now applied to the re-review answer too. A bot declaring no marker for the shape
is unaffected.

**An answer is WITHHELD while the bot's review is still running.** When a poll
would complete on a match and the bot's completion check-run is positively
observed in progress (:func:`read_bot_in_progress`), the await does not complete
on it and the envelope does not report it as the match — it sets
``answer_withheld_in_progress`` instead. A review that is still running has not
answered yet, so neither a comment naming no commit (not its decline) nor one
naming the head (not its verdict) is reported. Only a positive ``in_progress``
observation withholds: a concluded check, a check never posted, a bot declaring
no ``completion_check_name``, and a failed read all leave the match exactly as it
stands.

The second signal exists because a bot that posts its review as one persistent
issue comment and submits no review object could otherwise only ever time out.
It is generic: no bot is named in code, and every bot's comment is equally valid
evidence that it responded. The envelope names which signal fired so the caller
is never misled about the strength of the evidence.

The bot-kind set, the login->bot_kind map, and each trigger comment are all
DERIVED from the registry (``bot_registry``), whose data source is the per-bot
standards docs. ``BOT_KINDS`` (imported from ``_findings_core``, itself derived
from the same registry) remains the argparse ``choices=`` surface, so a new bot
is added by dropping a ``standards/{bot_kind}.md`` doc — no code change here.

**The refusal re-trigger guard runs INSIDE ``request_fresh_review``, and that
placement is the whole point.** The rule it enforces — do not ask a bot again
while it is refusing for quota reasons — already existed as prose, and was
violated roughly six hours later by a loop that posted a trigger comment every
two minutes for most of an hour, spending the bot's separate chat-message quota
and removing the recovery path entirely. A rule a workflow is merely TOLD to obey
is a discretionary call at the moment it matters least. So the guard sits at the
single chokepoint every bot's trigger comment passes through: there is exactly
ONE ``_github.post_pr_comment`` call site in this module, because one generic
strategy serves every bot, and :meth:`_ReReviewStrategy.request_fresh_review`
consults :func:`read_rate_window` BEFORE reaching it. No per-bot branch, and no
caller can route around it while still posting a trigger.

The guard refuses ONLY on a positive observation — a rate window that is claimed
and unexpired — and returns ``status: refused`` / ``reason: window_open`` naming
the holder and the seconds remaining, as a RETURNED ENVELOPE rather than an
exception. Every other observation permits the post. That is what keeps the
ordinary post-merge re-review path safe BY CONSTRUCTION rather than by a
carve-out: ``rate-window check`` reports ``expired: true`` for a bot with no
stored record, so a re-review that followed no refusal is authorized through the
same predicate that refuses one that did. The read is manage-locks' existing
NON-MUTATING ``rate-window check`` path — no second counter is kept here, and no
claim is taken.

``recovery-action`` exposes :func:`resolve_recovery_action`, which DERIVES the
recovery move from the bot registry rather than assuming one. ⛔ **That verb is a
SELECTION the workflow must still make; it is not a second, weaker guard.**
Nothing is enforced by calling it and nothing is bypassed by skipping it — the
unbypassable posture is the ``request_fresh_review`` guard above, and this verb
only answers *which* recovery is worth attempting once a refusal has been seen.

**A refusal carries a CONDITION, and one condition is not a limit.** Every refusal
record names what the bot's reply reports (``_github_pr.refusal_condition``):
``rate_limited`` for a limit that was hit, ``no_unreviewed_commit`` for a reply
saying every commit on the PR is already reviewed. The second is recognised from
the bot's registry ``no_unreviewed_commit_patterns`` and is never waited for —
no window is open, so no window is claimed. :func:`resolve_recovery_action` reads
the condition first and resolves it from two observations the caller supplies:
where that bot's review stands for the merge candidate (``credited``, ``stale``,
``undecidable`` or ``absent``), and how many of its findings are still pending. A
credited review resolves ``accept_review_on_record`` when nothing is pending and
``await_triage`` when something is; a stale one resolves ``leave_to_stale_review``;
an undecidable one — the producer could not say where the review stands —
resolves ``unmeasured``. None of the four posts anything. Only an absent review
resolves ``post_escalated_command``, and ``re-review --escalated`` then posts the
bot's registry ``escalated_trigger_comment`` instead of its ordinary trigger.

**A notice whose window is already over arms no wait.** The comment detector marks
a ``rate_limited_bots[]`` record ``stale`` when the window its notice stated had
elapsed by the time the notice was read (``_github_pr.notice_is_stale``).
:func:`resolve_recovery_action` receives that as ``notice_stale`` and resolves
``settle_stale_notice`` for it instead of ``await_window``: no window is claimed and
none is waited for. One observation overrides the settle: when the caller reports
no review by the bot on record (``review_on_record: absent``), the notice is not
"nothing to do" — the bot never answered — so it resolves ``trigger_stale_notice``
within the attempt budget (``escalate_exhausted`` once that is spent), and the
caller posts the ordinary trigger once and claims the window after it. A caller
that already holds a claim made on that notice passes ``attempt_held`` and is
routed to the elapsed arms, so the event its claim bought is still
delivered.

The escalated command passes through the same chokepoint as the ordinary one, so
the rate-window guard above applies to it unchanged. One further guard applies to
it alone (:meth:`_ReReviewStrategy._escalated_post_refusal`): it is posted at most
once per reply. When the same command already sits on the PR after the bot's
newest comment, the bot has not answered it yet and it is not posted again.

Usage:
    github_re_review.py re-review --pr-number N --bot-kind coderabbit \
        --head-sha SHA --push-time ISO8601 [--timeout SECONDS] [--escalated] \
        --plan-id PLAN_ID
    github_re_review.py recovery-action --bot-kind coderabbit [--cause size|quota] \
        [--condition rate_limited|no_unreviewed_commit] \
        [--review-on-record credited|stale|undecidable|absent] [--pending-findings N] \
        [--window-expired true|false] [--attempts-remaining N] \
        [--attempt-held true|false] [--notice-stale true|false] [--plan-id PLAN_ID]

Output: TOON format
"""

import argparse
import sys
from datetime import UTC, datetime
from typing import Any

import bot_registry
import github_ops as _github
from _findings_core import BOT_KINDS
from _github_pr import (
    _REVIEW_COVERAGE_MARKER,
    REFUSAL_CAUSE_QUOTA,
    REFUSAL_CAUSE_SIZE,
    REFUSAL_CONDITION_NO_UNREVIEWED_COMMIT,
    REFUSAL_CONDITIONS,
    REFUSAL_LAYER_ENUMERATIVE,
    REFUSAL_LAYERS,
    REFUSAL_QUOTA_SCOPE_ACCOUNT,
    REFUSAL_QUOTA_SCOPES,
    _extract_rate_limit_eta,
    _is_unrecognised_refusal,
    commit_tokens,
    is_finished_review,
    rate_limit_eta_seconds,
    refusal_cause,
    refusal_condition,
    refusal_layers,
    refusal_quota_scope,
    refusal_size_cap,
    review_coverage_is_finished,
    review_coverage_marker_present,
    review_coverage_verdict,
)
from ci_base import (
    DEFAULT_CI_INTERVAL,
    DEFAULT_CI_TIMEOUT,
    extract_routing_args,
    make_error,
    poll_until,
    register_subcommands,
    safe_main,
    serialize_toon,
    set_default_cwd,
)

# Explicit re-export (`as` the same name): the runbook lane reads the provider's RAW
# comment bodies through this module, the import-order-safe entry into ``github_ops``
# and ``_github_pr``. The `as` form is what tells ruff this is a re-export rather than
# an unused import.
from github_ops import fetch_pr_comments_data as fetch_pr_comments_data

register_subcommands({'re-review', 'recovery-action'})

# A refusal notice is short by construction, but the envelope it is recorded on is
# serialized as TOON, whose scalar values are single-line. The recorded body is
# therefore whitespace-collapsed to one line and truncated to this many characters
# — enough to identify the notice in a decision log without risking a multi-line
# value that would be silently clipped at the transport layer.
_REFUSAL_BODY_EXCERPT_CHARS = 300


def _now_iso() -> str:
    """Current UTC time as an ISO-8601 string (used as the post-comment time)."""
    return datetime.now(UTC).isoformat()


def _parse_iso(value: str) -> datetime | None:
    """Parse an ISO-8601 timestamp; return None on any malformed input.

    GitHub timestamps end in ``Z``; normalize to ``+00:00`` for fromisoformat.
    Timezone-naive datetimes are normalized to UTC so comparisons with
    timezone-aware GitHub API timestamps never raise a TypeError.
    """
    if not value:
        return None
    normalized = value.replace('Z', '+00:00')
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


# A reviewed-commit reference is recognised WHEREVER the evidence carries it, not
# only when the whole field IS the bare SHA. The same reviewed-commit evidence
# arrives in more than one shape — a bare 40-hex token, or the SHA sitting inside a
# ``…/commit/{sha}`` permalink — and comparing the whole field for string equality
# recognises only the first. The second then failed to match a review OF the awaited
# HEAD, the resolver fell through to the weaker comment discriminator, and the
# envelope published ``head_sha_verified: false`` — an incremental-review decline the
# bot never made.
#
# ⛔ **This predicate fails toward BLOCKING, which is the opposite direction from the
# rest of the refusal stack.** A manufactured decline is consumed as the ``declined``
# taxonomy member, which is blocking and whose documented remedy is to ACCEPT the
# decline rather than re-trigger — so the false verdict does not merely mislead, it
# stops a merge and steers the operator away from the retry that would have exposed
# it. The correction is therefore a WIDENING of where the SHA may sit, and a fix that
# only tightened recognition would make the live defect strictly worse.
#
# The widening is in LOCATION ONLY. Every extracted token is still compared for
# EQUALITY against the awaited head SHA, so a review naming a genuinely different
# commit still does not match. Abbreviated / prefix matching is deliberately NOT
# introduced: that would widen WHICH commit counts rather than merely where its SHA
# may appear, and it would leave the negative control unable to tell "found the
# awaited commit" from "matched something SHA-shaped".
#
# The extraction itself is ``_github_pr.commit_tokens`` — the one commit recogniser,
# shared with the participation currency test — so this predicate and that test read
# a commit reference from the same places. Its surrounding-character guards are what
# keep a SLICE of a longer alphanumeric run from being read as a SHA.


def _references_head_sha(evidence: str, head_sha: str) -> bool:
    """Return True when ``evidence`` names ``head_sha`` as a commit reference.

    ``evidence`` is whichever field carries a bot's reviewed-commit claim on the
    record being matched: the ``commit_sha`` of a review record on the review path,
    and the comment BODY on the issue-comment path. The predicate is the same on
    both, deliberately — where the SHA sits is a property of the publish shape the
    bot chose, not of whether it reviewed the commit. It may be the bare SHA, or it
    may carry the SHA embedded in a commit URL; both name the same commit, so both
    are recognised. Every SHA-shaped token in ``evidence`` is extracted and compared
    case-insensitively for EQUALITY against ``head_sha``.

    **Equality, never prefix.** A token that merely shares a leading run with
    ``head_sha`` does not match. That boundary is what makes the widening
    demonstrable: a matched negative control referencing a genuinely different
    commit must still fail, and it could not if this matched abbreviations.

    Fail-closed on either side being empty — an absent head SHA has nothing to
    verify against, and answering ``True`` there would verify every review at once.

    **The whole-field equality test is kept as an explicit FIRST arm, and that is
    what makes this function a provable SUPERSET of the comparison it replaces.**
    Extraction alone would not be: it recognises only SHA-SHAPED runs, so a
    reviewed-commit value that is not hex-shaped — which the awaited head SHA can
    equally be, since neither is validated as a SHA anywhere on this path — would
    yield no token and stop matching, turning a widening into a silent narrowing on
    exactly the predicate whose failures BLOCK a merge. Reaching the equality answer
    without depending on the token shape closes that.
    """
    if not evidence or not head_sha:
        return False
    target = head_sha.strip().lower()
    if evidence.strip().lower() == target:
        return True
    return target in commit_tokens(evidence)


def _verifies_head_sha(matched_signal: str, record: dict | None, head_sha: str) -> bool:
    """Return the envelope's ``head_sha_verified`` for the signal that matched.

    One predicate, two evidence FIELDS — which is the whole correction. A matched
    review already gated on :func:`_references_head_sha` over its ``commit_sha``
    (:meth:`_ReReviewStrategy._match_review` returns no review that failed it), so
    the review arm is ``True`` by construction and is not re-derived here. The
    comment arm runs that same predicate over the comment BODY, because the
    reviewed-commit claim of a bot that publishes no review object lives there.

    ⛔ **The comment arm is a WIDENING of what can verify, never of which commit
    counts.** ``_references_head_sha`` compares every extracted token for EQUALITY,
    so a comment naming a genuinely different commit — or naming none at all — still
    reports ``False`` and is still consumed as the ``declined`` member. That is what
    keeps the correction from laundering an ordinary "thanks, looking" comment into
    a verified review: the bot has to name THIS commit.

    Fail-closed on an unmatched signal and on an absent record: with nothing matched
    there is no evidence to verify against, and ``False`` is the direction that
    reports less than was observed rather than more.
    """
    if record is None:
        return False
    if matched_signal == 'review':
        return True
    if matched_signal == 'issue_comment':
        return _body_names_head(str(record.get('body') or ''), head_sha)
    return False


#: The substring that marks a registry answer-marker entry as the coverage marker.
#: Derived from the parser's own constant, so a rename cannot drift it.
_COVERAGE_MARKER_HINT = _REVIEW_COVERAGE_MARKER


def _answer_marker_present(body: str, answer_markers: tuple[str, ...]) -> bool:
    """Whether ``body`` carries one of a bot's answer markers, read through the parser.

    A plain literal is matched as a substring. A COVERAGE marker is decided by the
    production parser (:func:`review_coverage_marker_present`), never by substring:
    a quoted marker, one inside a closed fence, or one after an unterminated fence
    must not be admitted as an answer merely because the literal occurs in the body.
    The parser is the one reader of that marker's shape.
    """
    for marker in answer_markers:
        if _COVERAGE_MARKER_HINT in marker:
            if review_coverage_marker_present(body):
                return True
        elif marker in body:
            return True
    return False


def _admits_answer(body: str, answer_markers: tuple[str, ...]) -> bool:
    """Whether ``body`` may be admitted as the bot's answer.

    Two gates, both routed through the production parser for a coverage marker: the
    body must carry one of the bot's declared answer markers, and a coverage marker
    it carries must describe a READABLE, FINISHED review. A marker after an
    unterminated fence is present-but-unreadable, so it is not admitted; a marker
    inside a closed fence is a quote, so it is not admitted either.
    """
    if answer_markers and not _answer_marker_present(body, answer_markers):
        return False
    if review_coverage_marker_present(body) and not review_coverage_is_finished(body):
        return False
    return True


def _body_names_head(body: str, head_sha: str) -> bool:
    """Whether ``body`` names ``head_sha`` as the commit its review covered.

    A review-coverage marker is the comment's own STRUCTURED claim about the commit it
    covered, so it decides whenever it is present — including answering NO when it
    names another commit. Bare token extraction is the fallback for a comment that
    carries no marker, and it is what keeps a bot whose answer names the commit in prose
    (or in a permalink) verifying it.
    """
    coverage = review_coverage_verdict(body, head_sha)
    if coverage is not None:
        return coverage
    return _references_head_sha(body, head_sha)


def _resolve_refusal_class(bot_kind: str | None, refusals: list[dict]) -> str:
    """Return the recovery class a detected refusal arms.

    The bot's registry ``rate_limit_class`` is the DEFAULT (fail-closed to
    ``unknown`` for an unregistered bot), displaced by one per-refusal override: a
    refusal the enumerative arm had to catch resolves to ``unknown`` whatever the bot
    declares.

    The override exists because the two facts answer different questions. A
    ``rate_limit_class`` is declared per BOT and says how that bot's refusals
    normally behave; the enumerative layer is observed per REFUSAL and says only that
    nothing about this one was readable. Publishing ``awaitable_window`` beside
    ``layer: enumerative_unrecognised`` would assert a window nobody observed, and
    the caller would arm a wait on it — the failure
    ``automatic-review/standards/bot-participation-contract.md`` § "Refusal
    recognition is ENUMERATIVE" requires both recognition sites to avoid.

    **The quantifier is ANY, and it is ANY because the sibling site's is.**
    ``review_completeness`` receives this observation as a per-BOT membership test
    (``bot in unrecognised_refusal``, over a list the producer fills one record per
    COMMENT), so a bot with one readable refusal and one unreadable one is inside its
    override. An ``all``-quantifier here would leave that same bot reporting its
    declared class on this side while the completeness side reported
    ``refused_unknown`` — the two sites naming different states for one bot, which is
    exactly the divergence the contract forbids and this function exists to close.
    Matching the sibling is therefore not a weaker choice than ``all``; it is the one
    that makes the parity claim true.

    Returns ``''`` when no refusal was detected — there is nothing to arm.
    """
    if not refusals:
        return ''
    if any(record.get('layer') == REFUSAL_LAYER_ENUMERATIVE for record in refusals):
        return 'unknown'
    return bot_registry.rate_limit_class(bot_kind) if bot_kind else 'unknown'


def _body_excerpt(body: str) -> str:
    """Collapse ``body`` to one truncated line safe to carry on a TOON envelope."""
    collapsed = ' '.join(body.split())
    if len(collapsed) <= _REFUSAL_BODY_EXCERPT_CHARS:
        return collapsed
    return collapsed[:_REFUSAL_BODY_EXCERPT_CHARS] + '...'


# ---------------------------------------------------------------------------
# The rate-window read the trigger guard consults
# ---------------------------------------------------------------------------

#: The manage-locks notation the executor fallback invokes. The in-process import
#: is tried first; this is the SAME script reached by the other route, never a
#: second implementation of the read.
_MERGE_LOCK_NOTATION = 'plan-marshall:manage-locks:merge_lock'

#: The plan-less sentinel the guard reads under when its caller supplied no
#: ``--plan-id``. ``rate-window check`` only ECHOES that value — the stored record
#: is keyed by ``bot_kind`` alone, and the per-PR attempt budget by
#: ``(bot_kind, pr_number)`` — so the sentinel changes no verdict. Using one is
#: what stops an omitted ``--plan-id`` becoming a way to post past the guard.
_GUARD_PLAN_SENTINEL = 'NO_PLAN'

#: Wall-clock ceiling on the executor fallback, in seconds.
#:
#: The read behind it is a local JSON lookup that returns in well under a second;
#: this budget is sized for a cold interpreter start and a contended lock file,
#: not for the read itself. What it exists to bound is the OTHER outcome: an
#: executor that never returns. Unbounded, that call blocks the whole
#: automatic-review budget (900s) and the ``unreadable`` envelope this function
#: promises on a failed read never arrives — the guard stops being fail-open and
#: becomes fail-silent, taking the recovery path down with it. On expiry
#: ``subprocess.TimeoutExpired`` is raised, and the surrounding broad ``except``
#: turns it into that envelope like any other failure of this route.
_EXECUTOR_ROUTE_TIMEOUT_SECONDS = 30


def read_rate_window(plan_id: str, bot_kind: str, pr_number: int | str) -> dict[str, Any]:
    """Return manage-locks' NON-MUTATING read of ``bot_kind``'s rate-window claim.

    Delegates to ``merge_lock``'s ``rate-window check`` — the existing read path,
    reached by whichever route is available: the in-process import first, and the
    executor subprocess as the fallback when this process cannot import that
    module. Both routes run the same handler, so ``expired`` is computed in ONE
    place and this module never re-derives it. Nothing is claimed, no counter is
    incremented, and no window is released.

    The return is the payload that handler produced, whatever its shape. The
    caller's predicate is ``expired is False`` and nothing else, which is what
    makes every non-answer permit rather than refuse:

    - a bot with NO stored record answers ``status: free`` with ``expired: true``,
      so the ordinary post-merge re-review — one that followed no refusal at all —
      is authorized through the same predicate that refuses a live window. That is
      the property that keeps the guard carve-out-free, and it must be preserved;
    - a read that could not be performed at all carries NO ``expired`` key, so it
      permits. The direction is deliberate: refusing on an unreadable read would
      take the whole re-review path down whenever manage-locks is unreachable,
      which is a far larger failure than the one the guard exists to prevent. The
      guard refuses only on a POSITIVE observation of an unexpired claim.

    Returns ``{'status': 'unreadable', 'error': ...}`` when neither route worked —
    a shape carrying no ``expired`` key, so it reads as "no observation". The
    executor route is time-boxed by :data:`_EXECUTOR_ROUTE_TIMEOUT_SECONDS` so
    that "no observation" is something this function can still RETURN: an
    executor that never exits would otherwise hold the caller for the whole
    automatic-review budget and the envelope would never be produced at all.
    """
    try:
        import merge_lock
    # Broad by intent: ANY import failure falls back to the executor route below.
    except Exception as exc:
        in_process_error: str | None = f'in-process import failed: {exc}'
    else:
        in_process_error = None
        try:
            return dict(
                merge_lock.run_rate_window(
                    argparse.Namespace(
                        action='check',
                        plan_id=plan_id,
                        bot_kind=bot_kind,
                        pr_number=int(pr_number),
                        # The module's own declared default, read rather than
                        # re-literalled, so the budget this read reports is the
                        # budget a later `claim` would apply.
                        attempt_cap=merge_lock._DEFAULT_RECOVERY_ATTEMPT_CAP,
                    )
                )
            )
        # Broad by intent: any failure of the in-process route falls through to
        # the executor one rather than propagating out of a guard read.
        except Exception as exc:
            in_process_error = f'in-process check failed: {exc}'

    try:
        import subprocess

        from file_ops import get_executor_path
        from toon_parser import parse_toon

        proc = subprocess.run(
            [
                sys.executable,
                str(get_executor_path()),
                _MERGE_LOCK_NOTATION,
                'rate-window',
                'check',
                '--plan-id',
                plan_id,
                '--bot-kind',
                bot_kind,
                '--pr-number',
                str(pr_number),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=_EXECUTOR_ROUTE_TIMEOUT_SECONDS,
        )
        parsed = parse_toon(proc.stdout)
    # Broad by intent: an unreadable read is REPORTED as such, never raised — the
    # guard's contract is that a refusal is a returned envelope, so a read that
    # failed must not surface as an exception out of the trigger path.
    except Exception as exc:
        return {'status': 'unreadable', 'error': f'{in_process_error}; executor route failed: {exc}'}

    if not isinstance(parsed, dict):
        return {'status': 'unreadable', 'error': f'{in_process_error}; executor route returned non-dict TOON'}
    return parsed


# ---------------------------------------------------------------------------
# The completion read the in-progress answer hold consults
# ---------------------------------------------------------------------------


def read_bot_in_progress(pr_number: int | str, bot_kind: str) -> bool:
    """Return True only on a POSITIVE observation that ``bot_kind``'s review is still running.

    Delegates to the one check-run read ``github_pr bot_completion`` performs
    (``github_pr._read_bot_completion``), so "in progress" is computed in a single
    place and never re-derived here. ``github_pr`` is imported at call time: it
    imports this module at load, so a module-level import would close a cycle.

    Everything that is not a positive ``in_progress: true`` answers ``False``, which
    is the direction that changes nothing for the caller:

    - a bot whose registry ``completion_check_name`` is empty has no check-run to
      observe, and is answered without any provider read;
    - a check that concluded, or was never posted, is not running;
    - a read that failed for any reason is no observation at all. Reading it as
      "running" would withhold an answer on the strength of a read that never
      happened and turn every provider hiccup into a timeout.
    """
    check_name = bot_registry.completion_check_name(bot_kind)
    if not check_name:
        return False
    try:
        import github_pr

        result = github_pr._read_bot_completion(int(pr_number), bot_kind, check_name)
    # Broad by intent: a hold is armed only by a positive observation, so any
    # failure of the read reports "not observed running" rather than propagating
    # out of the poll.
    except Exception:
        return False
    return isinstance(result, dict) and result.get('in_progress') is True


# ---------------------------------------------------------------------------
# Recovery-action selection — DERIVED from the registry, never assumed
# ---------------------------------------------------------------------------

#: A refusal whose observed CAUSE is a diff-size ceiling. Waiting cannot move it.
RECOVERY_ACTION_ESCALATE_STRUCTURAL = 'escalate_structural'
#: The bot's declared class does not reopen on a useful timescale, or has never
#: been observed at all. Fail-closed per ADR-009.
RECOVERY_ACTION_ESCALATE_NOT_AWAITABLE = 'escalate_not_awaitable'
#: The per-(bot, PR) recovery budget is spent; a further attempt is not available.
RECOVERY_ACTION_ESCALATE_EXHAUSTED = 'escalate_exhausted'
#: The claim clock is still running — wait it out before doing anything else.
RECOVERY_ACTION_AWAIT_WINDOW = 'await_window'
#: Re-DELIVER a request the bot dropped, by closing and re-opening the PR.
RECOVERY_ACTION_CLOSE_AND_REOPEN = 'close_and_reopen'
#: Produce the event the bot re-reviews on by itself (new commits on the branch).
RECOVERY_ACTION_GENERATE_TRIGGER = 'generate_trigger'
#: The bot said no commit is unreviewed, a review by it is credited for the merge
#: candidate, and none of its findings is pending. Nothing is posted.
RECOVERY_ACTION_ACCEPT_REVIEW_ON_RECORD = 'accept_review_on_record'
#: The bot said no commit is unreviewed and a review by it is credited for the merge
#: candidate, but findings of it are still pending. Nothing is posted; the triage that
#: follows handles them.
RECOVERY_ACTION_AWAIT_TRIAGE = 'await_triage'
#: The bot said no commit is unreviewed, but its review on record is stale: the reply
#: is not strictly newer than the merge-candidate commit, so it does not speak for
#: that commit. Nothing is posted, and the stale-review path re-triggers the bot. A
#: reply that IS strictly newer credits the bot at the producer — whichever ground
#: its comment went stale on — so such a bot arrives here as ``credited``.
RECOVERY_ACTION_LEAVE_TO_STALE_REVIEW = 'leave_to_stale_review'
#: The bot said no commit is unreviewed and no review by it is on record at all. Post
#: its escalated command.
RECOVERY_ACTION_POST_ESCALATED_COMMAND = 'post_escalated_command'
#: The notice is stale: the window it stated had already elapsed when it was read, and
#: this caller holds no claim made on it. Nothing is claimed and nothing is waited for.
RECOVERY_ACTION_SETTLE_STALE_NOTICE = 'settle_stale_notice'
#: The notice is stale and no review by the bot is on record for the merge candidate,
#: with budget left and no open claim. Post the bot's ordinary trigger once, then claim
#: the window so the attempt counter advances and the next pass meets that claim.
RECOVERY_ACTION_TRIGGER_STALE_NOTICE = 'trigger_stale_notice'
#: No verdict was computed, because an input the derivation needs was absent.
#: Distinct from every arm above: it authorizes nothing.
RECOVERY_ACTION_UNMEASURED = 'unmeasured'

#: The declared action vocabulary, published on every return so a consumer or a
#: test validates a value against the producer's own population rather than a
#: hand-copied list. Same precedent as ``refusal_layers``.
RECOVERY_ACTIONS = (
    RECOVERY_ACTION_ESCALATE_STRUCTURAL,
    RECOVERY_ACTION_ESCALATE_NOT_AWAITABLE,
    RECOVERY_ACTION_ESCALATE_EXHAUSTED,
    RECOVERY_ACTION_AWAIT_WINDOW,
    RECOVERY_ACTION_CLOSE_AND_REOPEN,
    RECOVERY_ACTION_GENERATE_TRIGGER,
    RECOVERY_ACTION_ACCEPT_REVIEW_ON_RECORD,
    RECOVERY_ACTION_AWAIT_TRIAGE,
    RECOVERY_ACTION_LEAVE_TO_STALE_REVIEW,
    RECOVERY_ACTION_POST_ESCALATED_COMMAND,
    RECOVERY_ACTION_SETTLE_STALE_NOTICE,
    RECOVERY_ACTION_TRIGGER_STALE_NOTICE,
    RECOVERY_ACTION_UNMEASURED,
)

#: Where a bot's review stands for the merge candidate — the first observation the
#: ``no_unreviewed_commit`` arms resolve from. Read off the producer's participation
#: return, which has THREE disjoint per-bot outcomes plus the case of none:
#: ``credited`` when the bot is named in ``participated_bots[]``; ``stale`` when it is
#: named only in ``stale_participation_bots[]``; ``undecidable`` when the producer
#: could not decide it — the bot is named in ``undecidable_participation_bots[]``
#: (its comment was admissible evidence on a fetch whose merge candidate could not be
#: read), or it is named in none of the three lists on a fetch the producer reports
#: as incomplete (``fetch_complete: false``), where a review may sit in the part that
#: was not read; ``absent`` only when it is in none of the three lists on a complete
#: fetch.
REVIEW_ON_RECORD_CREDITED = 'credited'
REVIEW_ON_RECORD_STALE = 'stale'
REVIEW_ON_RECORD_UNDECIDABLE = 'undecidable'
REVIEW_ON_RECORD_ABSENT = 'absent'

#: The declared review-on-record vocabulary. The CLI derives its accepted set from
#: this tuple rather than restating the members.
REVIEW_ON_RECORD_STATES = (
    REVIEW_ON_RECORD_CREDITED,
    REVIEW_ON_RECORD_STALE,
    REVIEW_ON_RECORD_UNDECIDABLE,
    REVIEW_ON_RECORD_ABSENT,
)


def resolve_recovery_action(
    bot_kind: str,
    *,
    cause: str = '',
    condition: str = '',
    quota_scope: str = '',
    review_on_record: str = '',
    pending_findings: int | None = None,
    window_expired: bool | None = None,
    attempts_remaining: int | None = None,
    attempt_held: bool = False,
    notice_stale: bool = False,
    finished_review: bool | None = None,
) -> dict[str, Any]:
    """Return the recovery move a detected refusal arms, DERIVED from the registry.

    Every branch below reads a registry fact — ``rate_limit_class`` and
    ``trigger_semantics`` — rather than assuming how a bot behaves. Those two
    accessors already ship exactly the facts this needs and are unchanged by this
    function; ``trigger_semantics`` gains its first production consumer here.

    The order is load-bearing, and each step is here because reordering it
    produces a specific wrong answer:

    1. **An empty registry is UNMEASURED, checked first.** With no bots
       registered, ``rate_limit_class`` fails closed to ``unknown`` and would
       yield ``escalate_not_awaitable`` — a verdict that reads as derived while
       having been computed over an empty population. Publishing the population
       (ADR-019) and refusing to name a verdict over an empty one is the honest
       answer.

       **``condition: no_unreviewed_commit`` is resolved next, before the cause and
       the class, and it never reaches the window arms.** The bot said every commit
       is already reviewed, so there is no limit to classify and no window to
       claim. It resolves from two observations, and a missing one is
       ``unmeasured`` rather than a verdict: ``review_on_record`` (where the bot's
       review stands for the merge candidate — a :data:`REVIEW_ON_RECORD_STATES`
       member) and ``pending_findings`` (how many of its findings are still
       unresolved?). Four verdicts follow, and only one of them posts anything;
       a fifth review state is not a verdict at all:

       - ``undecidable`` resolves ``unmeasured`` with reason
         ``review_state_undecidable``, whatever ``pending_findings`` carries. The
         producer could not say where the review stands — the merge candidate was
         unreadable, or the fetch was incomplete — so the state is an observation
         nobody made, exactly as an omitted one is. It is a member of the
         vocabulary so that a caller holding that producer outcome has a value to
         pass that is NOT ``absent``: mapping an unread review onto ``absent``
         would select the one arm that posts.
       - ``credited`` with zero pending findings resolves
         ``accept_review_on_record`` — the review the pipeline was asking for
         exists and is fully handled.
       - ``credited`` with pending findings resolves ``await_triage`` — the review
         exists, and its open findings are the triage's to handle, not a reason to
         ask for another review.
       - ``stale`` resolves ``leave_to_stale_review`` — the bot has a review, but
         the merge candidate is newer than this reply, so the reply says nothing
         about the current commit. The stale-review path re-triggers the bot with
         its ordinary trigger, which now has a commit to review. ``stale`` carries
         that meaning because the producer credits a stale bot whose own
         ``no_unreviewed_commit`` reply is strictly newer than the merge-candidate
         commit (``github_pr._stale_review_covered_by_reply``), on either ground
         the bot went stale on — a failed ledger test or a comment naming another
         commit. The one remainder is a reply whose order against the commit could
         not be read (an unreadable or equal instant on either side): the producer
         fails closed and leaves the bot stale, and this arm is returned for it
         too.
       - ``absent`` resolves ``post_escalated_command`` — there is no review at
         all, and the ordinary trigger has just been answered with "nothing new",
         so only the bot's ``escalated_trigger_comment`` produces one.

       ``rate_limited`` and an empty condition take none of this and fall through
       to step 2 unchanged.
    2. **``cause: size`` resolves ``escalate_structural`` and DOMINATES the
       class.** A class is declared per BOT while a cause is observed per
       REFUSAL, and one bot can refuse for both at one class — so reading the
       class first hands an ``awaitable_window`` bot's size refusal the full
       claim-and-await recovery, spending a budget on a ceiling that no amount of
       waiting moves.
    3. **``hard_quota`` and ``unknown`` resolve ``escalate_not_awaitable``.**
       Fail-closed per ADR-009: a bot whose refusal shape has never been observed
       is never treated as awaitable. This is also where an UNREGISTERED
       ``bot_kind`` lands, by derivation rather than by a special case — the
       registry resolves it to ``unknown`` — and ``bot_kind_registered`` on the
       return is what tells the reader which of the two it was looking at.
    4. **Only ``awaitable_window`` reaches the window arms**, and they need BOTH
       observations. A missing window observation or a missing attempt budget is
       ``unmeasured``, never an authorizing verdict: acting on an unobserved
       window is the exact move that spent the bot's chat quota.
    5. **A STALE notice resolves ``settle_stale_notice`` — unless the attempt is
       already HELD, or no review by the bot is on record.** ``notice_stale`` is
       the refusal record's ``stale`` field: the window the notice stated had
       already elapsed when the notice was read. Such a notice describes no open
       window, so no window is waited for on its strength, and this arm sits ahead
       of the budget and window arms so that neither ``escalate_exhausted`` nor
       ``await_window`` is returned for a settled notice.

       **``review_on_record == 'absent'`` does not settle.** Settling there was the
       defect: a required bot that never reviewed was told "nothing to do", and
       every later pass met the same notice and settled it again. Such a notice
       proceeds through the budget and window arms instead — a spent budget
       (``attempts_remaining <= 0``) resolves ``escalate_exhausted``, a claim still
       running resolves ``await_window`` — and otherwise resolves
       ``trigger_stale_notice`` with reason ``stale_notice_no_review_on_record``:
       the caller posts the bot's ordinary trigger once and then claims the
       window, so the attempt counter advances and the next pass meets this
       caller's own unexpired claim (``await_window``) instead of triggering
       again. Every other review observation — ``credited``, ``stale``,
       ``undecidable``, or none supplied — still settles: only an observed
       absence is a reason to ask the bot.

       ``attempt_held=True`` skips this arm, for the same reason it skips the
       exhausted one. A caller that claimed a window on this notice and waited it
       out reads the notice again afterwards, and by then the notice IS stale —
       its window is the one that was just waited for. Settling there would drop
       the event the held claim bought, so the held attempt is delivered through
       the elapsed arms.

       The arm needs both window observations, like every arm after step 4. A
       consult that carries neither is ``unmeasured`` whether or not the notice is
       stale: whether this caller already holds a claim is only known once the
       window has been read.
    6. **An exhausted budget outranks the window arms — unless the attempt is
       already HELD.** ``attempts_remaining`` answers *may a FURTHER claim be
       made?*, never *may the event this claim already bought be delivered?*
       Those are different questions, and which one is being asked is a fact the
       arithmetic cannot recover: a successful claim INCREMENTS the ledger before
       it returns, so the cap-final claim — the one the primitive deliberately
       admitted — reports ``attempts_remaining: 0`` the moment it succeeds. A
       caller that then re-consults after waiting out its own claim would be told
       the budget is spent and would release without triggering anything, so a cap
       of one delivered zero recovery events and the default cap of ten delivered
       nine. ``attempt_held=True`` is the caller stating it holds such a claim; the
       exhausted arm is then skipped, because the attempt is already paid for and
       the cap was already enforced — by ``rate-window claim``'s own ``exhausted``
       refusal, which is where exhaustion is decided. The default is ``False``, so
       a pre-claim budget read (the honest use of a zero here) still escalates.
    7. **An OPEN claim resolves ``await_window``.** ⛔ A re-trigger inside the
       window RESETS it rather than shortening it — an advertised wait was
       observed going from 50 to 59 minutes — and spends quota doing so.
    8. **A flagged bot with a finished review on record SETTLES, before every
       cause, window and budget arm.** A bot declaring
       :meth:`bot_registry.BotRegistry.review_complete_after_handling` whose review
       is ``credited``, ``stale`` or ``undecidable`` has nothing to request and
       nothing to wait for: pending findings route to triage (``await_triage``), an
       unobserved findings state is ``unmeasured``, and everything else accepts the
       review on record (``accept_review_on_record``, reason
       ``review_on_record_done``). None of the three posts, so the done rule also
       removes the wait. The arm runs first, so a later structural size refusal
       cannot displace it either.
    9. **An ELAPSED claim resolves by the bot's ``trigger_semantics``**, with one
       exception for a bot that reviews only when explicitly asked: ``close_and_reopen``
       for that bot **only when no review by it is on record**
       (``review_on_record`` is not ``credited``/``stale``), and ``generate_trigger``
       for it when a review IS on record — re-delivering a request the bot already
       answered buys nothing, so the re-trigger is the productive event. An
       UNOBSERVED review state keeps ``close_and_reopen``, the fail-closed direction,
       because the policy's restriction names an observed review rather than an
       absent observation. ``generate_trigger`` is the answer for ``auto_on_push``
       either way. Close-and-reopen re-DELIVERS a request the bot dropped; it buys
       back no quota, because the limit is ACCOUNT-scoped and no PR-level move
       touches it. It is therefore worth nothing before the window is up, which is
       precisely why this arm is unreachable until then.

    **The ACCOUNT-SCOPE exception sits inside that arm, last.** A quota whose
    observed ``quota_scope`` is ``account`` cannot be reset by a new PR number, so
    the close-and-reopen the arm would otherwise choose is replaced by
    ``escalate_not_awaitable`` with reason ``account_scoped_quota`` — the operator
    decides. The per-PR default is unchanged: an unobserved scope, or a limit the bot
    counts per PR, keeps close-and-reopen exactly as before. Only the
    ``close_and_reopen`` return is displaced — an ``auto_on_push`` bot's
    ``generate_trigger`` and every arm above are untouched, because none of them
    moves the PR.

    ⛔ **The elapsed arm is named ``claim_window_elapsed``, never
    ``bot_window_reopened``.** What elapsed is the CLAIM clock this pipeline set,
    not the bot's real window: a stated ETA is an estimate (observed wrong by
    ~2.4x, then ~15x) and the real window slides. The arm lifts the guard's
    refusal without asserting that the bot is ready, and a name claiming the
    latter would be a claim nobody observed.
    """
    known = bot_registry.bot_kinds()
    rate_class = bot_registry.rate_limit_class(bot_kind)
    semantics = bot_registry.trigger_semantics(bot_kind)
    verdict: dict[str, Any] = {
        'bot_kind': bot_kind,
        'cause': cause,
        # What the bot's reply reported, and the two observations the
        # no-unreviewed-commit arms resolve from — published as received, so a
        # reader sees which of them was absent when the verdict is `unmeasured`.
        'condition': condition,
        'review_on_record': review_on_record,
        'pending_findings': pending_findings,
        'refusal_conditions': list(REFUSAL_CONDITIONS),
        'review_on_record_states': list(REVIEW_ON_RECORD_STATES),
        # The registry facts the derivation read, published so the verdict
        # names what it was computed FROM rather than only what it concluded.
        'rate_limit_class': rate_class,
        'trigger_semantics': semantics,
        # Which limit the refusal names — ``account`` or ``per_pr`` — published as
        # received with the empty string for an observation nobody made.
        'quota_scope': quota_scope if quota_scope in REFUSAL_QUOTA_SCOPES else '',
        # The command `post_escalated_command` would send. Empty when the bot
        # declares none — the `re-review --escalated` call then posts nothing and
        # says so.
        'escalated_trigger_comment': bot_registry.escalated_trigger_comment(bot_kind),
        # The population the membership test above ran against (ADR-019), and the
        # remedy an unregistered token is unreadable without.
        'known_bot_kinds': list(known),
        'known_bot_kind_count': len(known),
        'bot_kind_registered': bot_kind in known,
        'window_expired': window_expired,
        'attempts_remaining': attempts_remaining,
        # Which of the two questions the budget was read for — published so the
        # verdict names the observation that decided whether the exhausted arm
        # was even eligible, rather than only its conclusion.
        'attempt_held': attempt_held,
        # The refusal record's `stale` field as received — whether the window the
        # notice stated had already elapsed when the notice was read.
        'notice_stale': notice_stale,
        'finished_review': finished_review,
        'recovery_actions': list(RECOVERY_ACTIONS),
    }

    if not known:
        return {**verdict, 'action': RECOVERY_ACTION_UNMEASURED, 'reason': 'registry_empty'}
    # THE DONE RULE, once, ahead of every cause/window/budget arm. A flagged bot with
    # the producer's FINISHED-review observation and a review on record owes no later
    # review, so nothing is requested, waited for or escalated — not even a structural
    # size refusal on a later diff, which no re-review would cure. The observation is
    # required: a stale report or a credited participation alone can come from a
    # marker-bearing comment that never finished a review, so an unobserved value is
    # never done.
    if (
        bot_registry.review_complete_after_handling(bot_kind)
        and finished_review is True
        and review_on_record in (REVIEW_ON_RECORD_CREDITED, REVIEW_ON_RECORD_STALE, REVIEW_ON_RECORD_UNDECIDABLE)
    ):
        if pending_findings is None:
            return {**verdict, 'action': RECOVERY_ACTION_UNMEASURED, 'reason': 'no_findings_observation'}
        if pending_findings > 0:
            return {
                **verdict,
                'action': RECOVERY_ACTION_AWAIT_TRIAGE,
                'reason': 'review_on_record_done_findings_pending',
            }
        return {**verdict, 'action': RECOVERY_ACTION_ACCEPT_REVIEW_ON_RECORD, 'reason': 'review_on_record_done'}
    if condition == REFUSAL_CONDITION_NO_UNREVIEWED_COMMIT:
        # A value outside the vocabulary is an observation nobody made, exactly as
        # an omitted one is: it resolves `unmeasured`, never the posting arm.
        if review_on_record not in REVIEW_ON_RECORD_STATES:
            return {**verdict, 'action': RECOVERY_ACTION_UNMEASURED, 'reason': 'no_review_observation'}
        # The producer could not decide where the review stands. That is an
        # unobserved review state under its own name, and it is checked before the
        # findings observation so no value of that one can move it off `unmeasured`.
        if review_on_record == REVIEW_ON_RECORD_UNDECIDABLE:
            return {**verdict, 'action': RECOVERY_ACTION_UNMEASURED, 'reason': 'review_state_undecidable'}
        if pending_findings is None:
            return {**verdict, 'action': RECOVERY_ACTION_UNMEASURED, 'reason': 'no_findings_observation'}
        if review_on_record == REVIEW_ON_RECORD_STALE:
            return {
                **verdict,
                'action': RECOVERY_ACTION_LEAVE_TO_STALE_REVIEW,
                'reason': 'merge_candidate_newer_than_reply',
            }
        if review_on_record == REVIEW_ON_RECORD_ABSENT:
            return {**verdict, 'action': RECOVERY_ACTION_POST_ESCALATED_COMMAND, 'reason': 'no_review_on_record'}
        if pending_findings > 0:
            return {**verdict, 'action': RECOVERY_ACTION_AWAIT_TRIAGE, 'reason': 'findings_pending'}
        return {
            **verdict,
            'action': RECOVERY_ACTION_ACCEPT_REVIEW_ON_RECORD,
            'reason': 'review_on_record_findings_handled',
        }
    if cause == REFUSAL_CAUSE_SIZE:
        return {**verdict, 'action': RECOVERY_ACTION_ESCALATE_STRUCTURAL, 'reason': 'size_ceiling'}
    if rate_class != 'awaitable_window':
        return {**verdict, 'action': RECOVERY_ACTION_ESCALATE_NOT_AWAITABLE, 'reason': 'class_not_awaitable'}
    if window_expired is None:
        return {**verdict, 'action': RECOVERY_ACTION_UNMEASURED, 'reason': 'no_window_observation'}
    if attempts_remaining is None:
        return {**verdict, 'action': RECOVERY_ACTION_UNMEASURED, 'reason': 'no_attempt_budget_observation'}
    # A stale notice no claim is held on settles, unless the bot has no review on
    # record at all: only an observed `absent` takes the budget and window arms
    # below, and then triggers.
    stale_unheld = notice_stale and not attempt_held
    if stale_unheld and review_on_record != REVIEW_ON_RECORD_ABSENT:
        return {**verdict, 'action': RECOVERY_ACTION_SETTLE_STALE_NOTICE, 'reason': 'notice_window_elapsed'}
    if attempts_remaining <= 0 and not attempt_held:
        return {**verdict, 'action': RECOVERY_ACTION_ESCALATE_EXHAUSTED, 'reason': 'attempt_cap_exhausted'}
    if not window_expired:
        return {**verdict, 'action': RECOVERY_ACTION_AWAIT_WINDOW, 'reason': 'claim_window_open'}
    if stale_unheld:
        return {
            **verdict,
            'action': RECOVERY_ACTION_TRIGGER_STALE_NOTICE,
            'reason': 'stale_notice_no_review_on_record',
        }
    if semantics == bot_registry.TRIGGER_SEMANTICS_REQUIRES_EXPLICIT_TRIGGER:
        # Close-and-reopen re-delivers a request the bot DROPPED. A bot that already
        # reviewed an earlier head did not drop it — it answered, and the merge
        # candidate moved on — so re-delivering the whole PR buys nothing and the
        # operator policy bounds close-and-reopen to the no-review-on-record case.
        # Such a bot is re-triggered instead (`generate_trigger`), which is what the
        # caller's fallback path posts when no rebase can produce an event. A flagged
        # bot whose FINISHED review is on record settles on the done arm above; one
        # with no review on record falls through to here and takes
        # `close_and_reopen`, because the operator policy bounds close-and-reopen to
        # the no-review-on-record case.
        if review_on_record in (REVIEW_ON_RECORD_CREDITED, REVIEW_ON_RECORD_STALE):
            return {
                **verdict,
                'action': RECOVERY_ACTION_GENERATE_TRIGGER,
                'reason': 'claim_window_elapsed_review_on_record',
            }
        # An ACCOUNT-scoped quota outranks close-and-reopen. A new PR number resets
        # a per-PR limit and resets nothing on a limit counted against the account,
        # so re-delivering the request would spend a PR number on a move that cannot
        # help — the observed cycle of four PR numbers and three escalations. The
        # operator decides instead, through the ordinary not-awaitable escalation.
        if quota_scope == REFUSAL_QUOTA_SCOPE_ACCOUNT:
            return {
                **verdict,
                'action': RECOVERY_ACTION_ESCALATE_NOT_AWAITABLE,
                'reason': 'account_scoped_quota',
            }
        return {**verdict, 'action': RECOVERY_ACTION_CLOSE_AND_REOPEN, 'reason': 'claim_window_elapsed'}
    return {**verdict, 'action': RECOVERY_ACTION_GENERATE_TRIGGER, 'reason': 'claim_window_elapsed'}


# ---------------------------------------------------------------------------
# Strategy registry — one generic strategy parameterized by the trigger comment
# ---------------------------------------------------------------------------


class _ReReviewStrategy:
    """Generic re-review strategy parameterized by a bot's trigger comment.

    A single class serves every bot: ``request_fresh_review`` posts the
    ``trigger_comment`` this instance was built with (the bot's data-driven
    trigger from the registry) and returns the comment-post time;
    ``await_fresh_review`` is bot-independent. No per-bot subclass exists — the
    only thing that differs between bots is the trigger string, which is data.

    ``bot_kind`` is carried because ``request_fresh_review`` needs to know WHOSE
    rate window to consult before posting. The ``_STRATEGIES`` comprehension that
    builds these instances already has the key in hand, so it is threaded in
    there rather than re-derived from the trigger string.

    ``escalated_trigger_comment`` is the bot's second registry command — the one
    that re-reviews the whole changeset. It is data exactly as ``trigger_comment``
    is, and empty for a bot that declares none.
    """

    def __init__(self, trigger_comment: str, bot_kind: str, escalated_trigger_comment: str = '') -> None:
        self.trigger_comment = trigger_comment
        self.bot_kind = bot_kind
        self.escalated_trigger_comment = escalated_trigger_comment

    def _escalated_post_refusal(self, pr_number: int | str) -> dict | None:
        """Return a refusal envelope when the escalated command must NOT be posted, else ``None``.

        The escalated command spends one review from the bot's allowance each time
        it runs, so it is posted at most once per reply. The record of an earlier
        post is the PR itself: when a comment whose body IS the escalated command
        was posted after this bot's newest comment, the bot has not answered that
        command yet, and posting it again would spend a second review on the same
        request. Once the bot comments again, a later reply is a new one and the
        command may be posted for it. A bot comment's instant is the later of its
        ``updated_at`` and ``created_at``, so a comment the bot rewrote counts from
        its rewrite.

        Three refusals, each a returned envelope the caller branches on:

        - ``no_escalated_command`` — the bot's registry record declares none, so
          there is nothing to post in its name.
        - ``escalated_history_unreadable`` — the PR's comments could not be read.
          Unlike the rate-window read, an unreadable read REFUSES here: posting
          blind risks a second spent review, while not posting leaves a state the
          next pass re-reads.
        - ``escalated_command_already_posted`` — the command is on the PR, newer
          than every comment of this bot.
        """
        base = {
            'status': 'refused',
            'operation': 'request_fresh_review',
            'bot_kind': self.bot_kind,
            'pr_number': pr_number,
            'escalated': True,
        }
        command = self.escalated_trigger_comment.strip()
        if not command:
            return {**base, 'reason': 'no_escalated_command'}
        envelope = _github.fetch_pr_comments_data(int(pr_number))
        if envelope.get('status') != 'success':
            return {**base, 'reason': 'escalated_history_unreadable'}
        comments = [c for c in (envelope.get('comments') or []) if isinstance(c, dict)]
        # A bot comment is placed at the LATER of its `updated_at` and `created_at`,
        # as `_match_bot_comment` places it: a bot that answers by rewriting one
        # persistent comment never advances `created_at`, so ranking on that field
        # alone reads its answer as written before the command and refuses every
        # later post.
        bot_stamps = [
            stamp
            for c in comments
            if bot_kind_for_author(c.get('author')) == self.bot_kind
            for stamp in (
                _parse_iso(str(c.get('updated_at') or '')),
                _parse_iso(str(c.get('created_at') or '')),
            )
            if stamp is not None
        ]
        newest_bot_comment = max(bot_stamps) if bot_stamps else None
        for comment in comments:
            if str(comment.get('body') or '').strip() != command:
                continue
            posted = _parse_iso(str(comment.get('created_at') or ''))
            # A command whose time cannot be read counts as unanswered: the
            # direction that posts nothing.
            if posted is None or newest_bot_comment is None or posted > newest_bot_comment:
                return {**base, 'reason': 'escalated_command_already_posted'}
        return None

    def request_fresh_review(
        self,
        pr_number: int | str,
        push_time: str,
        *,
        plan_id: str | None = None,
        window_reader: Any = None,
        escalated: bool = False,
    ) -> dict:
        """Post this bot's explicit trigger comment; return ``{status, trigger_time}``.

        The returned ``trigger_time`` is the comment-post time — the lower bound
        a fresh review's ``submittedAt`` must exceed for ``await_fresh_review``
        to match. ``push_time`` is unused (retained for routing uniformity): the
        trigger time is always the comment-post time, never the push time.

        **The refusal re-trigger guard runs here, before the post.** This is the
        one place any bot's trigger comment is published, so enforcing the rule
        here makes it unbypassable rather than advisory — see the module
        docstring for the incident that made a mechanical backstop necessary. The
        guard consults :func:`read_rate_window` and refuses ONLY when that read
        positively reports a claimed, unexpired window (``expired is False``),
        returning a ``status: refused`` envelope naming the holder and the
        remaining seconds. It never raises: a refusal is a value the caller
        branches on, exactly as ``make_error`` is.

        Every other observation — including a bot with no stored record, and a
        read that could not be performed — permits the post. The no-record case is
        what makes the ordinary post-merge path safe by construction: it reports
        ``expired: true``, so a re-review that followed no refusal needs no
        special case to be authorized.

        ``window_reader`` is the injection seam: any
        ``(plan_id, bot_kind, pr_number) -> dict`` callable, defaulting to
        :func:`read_rate_window`. It exists so a test can drive both sides of the
        predicate without a real lock store; it is deliberately not a CLI flag,
        because an operator has no reason to substitute the read.

        ``escalated=True`` posts the bot's ``escalated_trigger_comment`` instead of
        its ordinary trigger. The rate-window guard runs first and unchanged, so
        the escalated command is never posted into an open window either; only
        then is :meth:`_escalated_post_refusal` consulted, which refuses a second
        post of a command the bot has not answered yet. Both commands leave
        through the one ``post_pr_comment`` call below.

        **A flagged bot's review on record refuses both commands.** Before either
        guard, a bot declaring
        :meth:`bot_registry.BotRegistry.review_complete_after_handling` is refused
        with ``reason: review_on_record_done`` when this pull request already holds
        a qualifying review by it, because one handled review is the review and a
        further request spends the bot's allowance for nothing. A pull request with
        no qualifying review is untouched: the first trigger posts, and so does every
        bot that does not declare the flag.
        """
        reader = read_rate_window if window_reader is None else window_reader
        if bot_registry.review_complete_after_handling(self.bot_kind):
            # The done rule, enforced at the one post chokepoint so it cannot be
            # bypassed by a caller that skipped its own check. The read answers
            # three ways and only a POSITIVE "the review is on record" refuses:
            # an unreadable history permits the post for the same reason the rate
            # window does — refusing there would take the whole re-review path
            # down whenever the fetch is unreachable, a far larger failure than
            # the redundant comment it would prevent.
            if _qualifying_review_on_record(pr_number, self.bot_kind) is True:
                return {
                    'status': 'refused',
                    'operation': 'request_fresh_review',
                    'reason': 'review_on_record_done',
                    'bot_kind': self.bot_kind,
                    'pr_number': pr_number,
                    'escalated': escalated,
                }
        observation = reader(plan_id or _GUARD_PLAN_SENTINEL, self.bot_kind, pr_number)
        if observation.get('expired') is False:
            return {
                'status': 'refused',
                'operation': 'request_fresh_review',
                'reason': 'window_open',
                'bot_kind': self.bot_kind,
                'pr_number': pr_number,
                'holder': observation.get('holder') or '',
                'seconds_remaining': observation.get('seconds_remaining', 0.0),
            }

        comment = self.trigger_comment
        if escalated:
            refusal = self._escalated_post_refusal(pr_number)
            if refusal is not None:
                return refusal
            comment = self.escalated_trigger_comment.strip()

        post_result = _github.post_pr_comment(pr_number, comment)
        if post_result.get('status') != 'success':
            return make_error('request_fresh_review', post_result.get('error', 'failed to post trigger comment'))
        return {'status': 'success', 'trigger_time': _now_iso()}

    def await_fresh_review(
        self,
        pr_number: int | str,
        head_sha: str,
        trigger_time: str,
        *,
        bot_kind: str | None = None,
        timeout: int = DEFAULT_CI_TIMEOUT,
        interval: int = DEFAULT_CI_INTERVAL,
        in_progress_reader: Any = None,
    ) -> dict:
        """Poll until either completion signal for ``bot_kind`` is observed.

        Identical for every bot. The review match is checked first and wins when
        both are present. Returns a TOON envelope carrying ``matched``,
        ``matched_signal`` (``review`` | ``issue_comment`` | empty when
        unmatched), the matched record, and ``head_sha_verified``.

        Three observations keep the await from completing on something that is not
        the bot's finished answer. Two are reported on the envelope:

        - ``acknowledged`` / ``acknowledgments`` — the bot confirmed the command
          (:func:`is_acknowledgment_comment`). Never the match; the poll continues.
        - ``answer_withheld_in_progress`` — a record matched while the bot's
          review was positively observed still running. The await does not
          complete on it and it is not reported as the match, so it can be
          consumed neither as a decline nor as a verified review. A record that
          names ``head_sha`` is withheld too: CodeRabbit's in-progress summary
          names the head as the end of the range it is reviewing, so naming the
          head is no evidence the review finished.

        The third leaves no trace by design: a comment of a bot that declares an
        ``issue_comment`` verdict marker is no answer unless it carries the marker
        (see :meth:`_match_bot_comment`), so the walkthrough and the in-progress
        summary are skipped before they could match.

        ``in_progress_reader`` is the injection seam for the hold: any
        ``(pr_number, bot_kind) -> bool`` callable, defaulting to
        :func:`read_bot_in_progress`. It is consulted at most once per poll, and
        only when the poll's outcome would otherwise be a match — every other poll
        costs no completion read. Only a positive ``in_progress`` observation
        withholds; every other answer of the reader leaves the match as it stands.

        ``head_sha_verified`` is decided on BOTH paths by the same
        :func:`_references_head_sha` predicate, run over whichever field the matched
        record carries the reviewed-commit claim in — the review's ``commit_sha``, or
        the comment's BODY. It is emphatically NOT "true only on the review path":
        that shortcut manufactured a decline for every bot whose sole declared
        publish shape is an issue comment naming its reviewed commit as a permalink.
        See the module docstring's signal-2 entry for the incident and the taxonomy
        consequence.

        Where several of the bot's comments are eligible,
        :meth:`_match_bot_comment` prefers one whose body names ``head_sha``, so an
        earlier non-verifying comment cannot mask a later verifying one.

        Args:
            pr_number: PR to poll.
            head_sha: Commit the fresh review must have reviewed. Gates the review
                match, and is the value the matched comment's body is checked
                against on the comment path.
            trigger_time: ISO-8601 lower bound both signals must post-date.
            bot_kind: The awaited bot. Required for BOTH paths — each gates on
                the record's author resolving to this kind, so without it there
                is no authorship to gate on and nothing matches (fail-closed,
                never "any review or comment counts").
            timeout: Poll budget in seconds.
            interval: Seconds between polls.
        """
        trigger_dt = _parse_iso(trigger_time)
        if trigger_dt is None:
            return make_error('await_fresh_review', f'Invalid trigger_time: {trigger_time!r}')

        reader = read_bot_in_progress if in_progress_reader is None else in_progress_reader

        def _match(data: dict) -> tuple[str, dict | None, list[dict], list[dict]]:
            """Return ``(matched_signal, record, refusals, acknowledgments)`` for the strongest signal present."""
            refusals: list[dict] = []
            acknowledgments: list[dict] = []
            review = self._match_review(data.get('reviews') or [], head_sha, trigger_dt, bot_kind, refusals)
            if review is not None:
                return 'review', review, refusals, acknowledgments
            comment = self._match_bot_comment(
                data.get('comments') or [], head_sha, bot_kind, trigger_dt, refusals, acknowledgments
            )
            if comment is not None:
                return 'issue_comment', comment, refusals, acknowledgments
            return '', None, refusals, acknowledgments

        def _check() -> tuple[bool, dict]:
            envelope = _github.fetch_pr_reviews_with_commits(pr_number)
            if envelope.get('status') != 'success':
                return False, {'error': envelope.get('error', 'fetch failed')}
            comments: list[dict] = []
            if bot_kind:
                comment_envelope = _github.fetch_pr_comments_data(int(pr_number))
                if comment_envelope.get('status') == 'success':
                    comments = comment_envelope.get('comments') or []
            data = {**envelope, 'comments': comments}
            # The completion read rides the poll's own data, so the verdict below is
            # a pure function of what THIS poll fetched. It is taken only when the
            # poll would otherwise end on a match — the one outcome the observation
            # can change.
            _matched_signal, record, _refusals, _acknowledgments = _match(data)
            data['bot_in_progress'] = bool(bot_kind and record is not None and reader(pr_number, bot_kind))
            return True, data

        def _resolve(data: dict) -> tuple[str, dict | None, list[dict], list[dict], bool]:
            """Return ``(matched_signal, record, refusals, acknowledgments, withheld)``.

            ``withheld`` is True when a record matched while the bot's review was
            observed still running. That record is then NOT the match: a running
            review has not answered yet, whatever the record names. One that names
            the awaited HEAD is withheld too — an in-progress summary names the head
            as the end of the range under review, so naming it proves nothing about
            a review that has not finished.
            """
            matched_signal, record, refusals, acknowledgments = _match(data)
            if data.get('bot_in_progress') and record is not None:
                return '', None, refusals, acknowledgments, True
            return matched_signal, record, refusals, acknowledgments, False

        def _is_complete(data: dict) -> bool:
            return _resolve(data)[1] is not None

        poll_result = poll_until(_check, _is_complete, timeout=timeout, interval=interval)

        if poll_result.get('error'):
            return make_error('await_fresh_review', poll_result['error'])

        matched_signal, record, refusals, acknowledgments, withheld = _resolve(poll_result.get('last_data') or {})
        # A detected refusal ARMS a recovery strategy instead of vanishing into an
        # indistinguishable timeout. It never counts as a completed review, so
        # `matched` is unaffected — the caller branches on `matched: false` AND
        # `refusal_detected: true` to enter the recovery sequence, and on
        # `matched: false` with `refusal_detected: false` to treat the run as a
        # genuine no-response timeout.
        # The reset time the envelope reports is taken from ONE refusal record — the
        # first that states a readable duration, else the first that states any text
        # at all — so `refusal_eta`, `refusal_eta_seconds` and `refusal_eta_extracted`
        # always describe the same notice and never mix two.
        eta_source = next(
            (r for r in refusals if r['eta_extracted']),
            next((r for r in refusals if r['eta']), None),
        )
        refusal_eta = eta_source['eta'] if eta_source else ''
        refusal_eta_seconds = eta_source['eta_seconds'] if eta_source else None
        return {
            'status': 'success',
            'operation': 'await_fresh_review',
            'pr_number': pr_number,
            'head_sha': head_sha,
            'trigger_time': trigger_time,
            'matched': record is not None,
            'matched_signal': matched_signal,
            'matched_review': record if matched_signal == 'review' else {},
            'matched_comment': record if matched_signal == 'issue_comment' else {},
            'head_sha_verified': _verifies_head_sha(matched_signal, record, head_sha),
            # The bot confirmed the command without answering it. Never a match and
            # never a refusal — `matched` and `refusal_detected` are unaffected — but
            # `matched: false` beside `acknowledged: true` says the bot received the
            # request, which a bare timeout cannot.
            'acknowledged': bool(acknowledgments),
            'acknowledgments': acknowledgments,
            # A record matched while the bot's review was observed still running —
            # whether or not it named the awaited HEAD — so it was not reported as the
            # match. `matched: false` beside this flag is "still reviewing", never a
            # decline and never a verified review.
            'answer_withheld_in_progress': withheld,
            'refusal_detected': bool(refusals),
            # The recovery strategy the refusal arms, from the bot's registry
            # `rate_limit_class` (fail-closed to `unknown`). Empty when no refusal
            # was detected — there is nothing to arm.
            #
            # OVERRIDDEN to `unknown` when ANY detected refusal had to be caught by
            # the enumerative arm. A notice no arm could READ supports no claim about
            # its own awaitability, so publishing the bot's declared
            # `awaitable_window` beside `layer: enumerative_unrecognised` would arm a
            # wait on a window nobody observed — the same contradiction
            # `--unrecognised-refusal-bots` displaces on the completeness side. Both
            # recognition sites must name the same state for one refusal.
            #
            # The quantifier MATCHES the sibling's: `review_completeness` takes this
            # as a per-BOT membership test over a list the producer fills per COMMENT,
            # so `any` is what keeps the two sites in agreement on a bot that refused
            # more than once. See `_resolve_refusal_class`.
            'refusal_class': _resolve_refusal_class(bot_kind, refusals),
            'refusal_eta': refusal_eta,
            # The same reset time as whole seconds, and the explicit statement of
            # whether one was read. `refusal_eta_extracted: false` beside
            # `refusal_detected: true` says the bot refused and stated no reset time
            # this pipeline could read; `refusal_eta_seconds` is then `None`, never 0.
            'refusal_eta_seconds': refusal_eta_seconds,
            'refusal_eta_extracted': refusal_eta_seconds is not None,
            'refusals': refusals,
            # The declared population of ``layer`` values, published so a consumer or
            # test asserts against the vocabulary the producer actually emits rather
            # than a hand-copied list that could drift from it. Same precedent as
            # ``landing_states`` on ``pr landing-state``. Emitted unconditionally, so
            # a reader can tell an arm that did not fire from one that no longer
            # exists.
            'refusal_layers': list(REFUSAL_LAYERS),
            'timed_out': poll_result.get('timed_out', False),
            'polls': poll_result.get('polls', 0),
            'duration_sec': poll_result.get('duration_sec', 0),
        }

    @staticmethod
    def _refusal_record(body: str, bot_kind: str | None, source: str) -> dict | None:
        """Return a refusal RECORD when ``body`` is a refusal notice, else ``None``.

        The same recognition stack the producer applies, arm for arm: the awaited
        bot's registry ``refusal_patterns`` (case-insensitive substring containment)
        first, then the structural :func:`_is_rate_limit_notice` for an
        unknown/unregistered bot or a notice-shaped phrasing not yet captured as
        data, then the enumerative :func:`_is_unrecognised_refusal` for a body no
        earlier arm could read. When ``bot_kind`` is ``None`` neither the registry
        arm nor the enumerative arm can fire — both require a registered bot — so
        only the structural test applies. The first two arms are read through
        ``_github_pr.refusal_layers``, the provenance seam that reports WHICH arms
        fired, so this path cannot drift from the producer's recognition rule; the
        enumerative arm is consulted beside it because it runs at a later pipeline
        position and is deliberately not one of the layers.

        **``None`` means one thing: no arm of the stack recognized this body.** The
        two situations it would otherwise conflate are "no refusal" and "a refusal
        nobody could recognize", and the second would silently reach
        :meth:`_match_review`, which admits a body that "is not a refusal notice" as
        a genuine review — reporting ``head_sha_verified: true`` while asserting that
        the new HEAD had been reviewed by a bot that had in fact declined.

        **Fail-safe direction.** :func:`_is_unrecognised_refusal` returns ``False``
        when no threshold has been derived, so with none available this function
        never fires. The
        enumerative arm can therefore never make this path stricter than the
        evidence supports.

        The data layer reads ``refusal_patterns``, NEVER ``ignore_patterns``. The
        two lists answer different questions: ``ignore_patterns`` names routine
        sections of a *successful* review (CodeRabbit's no-op review line and its
        ``✏️ Learnings added`` notice), so reading it here would classify ordinary
        successful reviews as refusals and let a bot that reviewed fine be reported
        as having declined. ``refusal_patterns`` names only what a bot publishes
        when it DECLINES, so a match is positive evidence of non-participation.

        A detected refusal is RECORDED rather than merely reported as a boolean.
        A refusal still does NOT count as a completed review — that behaviour is
        correct and preserved — but the record is what lets the caller ARM a
        recovery strategy instead of seeing an indistinguishable bare timeout. The
        record carries:

        - ``source`` — which discriminator saw it (``review`` / ``issue_comment``);
        - ``bot_kind`` — the awaited bot (``''`` when none was supplied);
        - ``layer`` — which arm of the stack fired, named from the shared
          vocabulary :data:`_github_pr.REFUSAL_LAYERS` (that tuple is the single
          place the arms are named, so an arm added there is reportable here with
          no edit to this list). The value tells a reader how much is actually
          KNOWN about the refusal: ``registry_refusal_patterns`` means the bot's
          own declared phrasing matched, so the notice was READ as data;
          ``structural_fallback`` means it was recognized by notice SHAPE alone;
          ``enumerative_unrecognised`` means no arm could read it at all — the
          weakest, recording only that the body was not review
          feedback. A reader must not treat them as interchangeable: the last one
          supports no claim about WHY the bot declined;
        - ``eta`` — the reset time the notice itself stated, parsed through the
          bot's registry ``rate_limit_eta_patterns``, or ``''`` when the bot
          declares no patterns or the notice states no ETA;
        - ``eta_seconds`` — that reset time as whole seconds
          (:func:`_github_pr.rate_limit_eta_seconds`), or ``None`` when none could
          be read;
        - ``eta_extracted`` — ``True`` exactly when ``eta_seconds`` is a number. Its
          ``False`` is the explicit statement that this refusal yielded no reset
          time. Both fields carry the same meaning as on the producer's
          ``rate_limited_bots`` record;
        - ``cause`` — the orthogonal SIZE-vs-QUOTA axis (:func:`refusal_cause`),
          carrying the SAME discriminators the producer's ``rate_limited_bots``
          record carries, so a consumer reads one vocabulary from both. It is
          independent of the awaitability axis: a size refusal and a quota refusal
          can share one ``rate_limit_class``, so the cause cannot be derived from
          the class, and a recovery path that lacked it offered a wait for a
          ceiling that waiting does not move;
        - ``cap`` — the ceiling the size notice itself stated
          (:func:`refusal_size_cap`), or ``''`` when it stated none. Empty reports
          as UNKNOWN and is never defaulted: a figure nobody observed would make
          the recorded gap look audited when it was not;
        - ``condition`` — what the reply reports (:func:`refusal_condition`), from
          the same vocabulary the producer's ``rate_limited_bots`` record carries:
          ``rate_limited`` for a limit that was hit, ``no_unreviewed_commit`` for a
          reply saying every commit is already reviewed. A consumer reads it
          BEFORE ``cause`` and before the envelope's ``refusal_class``: a
          ``no_unreviewed_commit`` record is not a limit and is never waited for;
        - ``body`` — a whitespace-collapsed, truncated excerpt (see
          :func:`_body_excerpt`).

        ``cause``, ``cap`` and ``condition`` are emitted on EVERY refusal record, so
        the shape does not vary by cause or by condition; on a quota refusal
        ``cause`` is ``quota`` and ``cap`` is ``''``. Both are computed from the body even when
        ``bot_kind`` is ``None`` — the accessors are registry-keyed, so an
        unregistered bot yields the ``quota`` default and an empty cap rather than
        an absent key.

        Accepted tradeoff: a genuine review or comment whose body happens to quote
        a ``refusal_patterns`` substring is skipped as a refusal. That is
        deliberate — a truthful non-match is recoverable, whereas a false
        ``head_sha_verified: true`` silently asserts review coverage that never
        happened. The tradeoff stays narrow because the registry arm reads the
        declared `refusal_patterns` (rare phrasing a bot publishes only when it
        declines), never `ignore_patterns` (headings every successful review emits),
        and the skip is RECORDED rather than swallowed.
        """
        if layers := refusal_layers(body, bot_kind):
            layer = layers[0]
        elif _is_unrecognised_refusal(body, bot_kind):
            layer = REFUSAL_LAYER_ENUMERATIVE
        else:
            return None
        eta = _extract_rate_limit_eta(body, bot_kind) if bot_kind else ''
        eta_seconds = rate_limit_eta_seconds(eta)
        return {
            'source': source,
            'bot_kind': bot_kind or '',
            'layer': layer,
            'eta': eta,
            'eta_seconds': eta_seconds,
            'eta_extracted': eta_seconds is not None,
            'cause': refusal_cause(body, bot_kind),
            'quota_scope': refusal_quota_scope(body, bot_kind),
            'cap': refusal_size_cap(body, bot_kind),
            'condition': refusal_condition(body, bot_kind),
            'body': _body_excerpt(body),
        }

    @staticmethod
    def _match_review(
        reviews: list[dict],
        head_sha: str,
        trigger_dt: datetime | None,
        bot_kind: str | None,
        refusals: list[dict],
    ) -> dict | None:
        """Return the first genuine ``bot_kind`` review matching ``head_sha`` and post-dating ``trigger_dt``.

        A review matches when its author resolves through :func:`bot_kind_for_author`
        to exactly ``bot_kind``, its reviewed-commit evidence REFERENCES ``head_sha``
        (:func:`_references_head_sha` — the SHA is recognised as a bare token or
        embedded in a commit URL, and is compared for equality either way), its
        ``submitted_at`` is strictly after ``trigger_dt``, AND its body is not a
        refusal notice (:meth:`_refusal_record`). Recognising the reference rather
        than string-comparing the whole field is what stops a URL-shaped value
        falling through to the comment discriminator and publishing
        ``head_sha_verified: false`` for a review that DID name this HEAD — a
        manufactured decline, and the one failure on this path that blocks a merge.
        A review with an unparseable
        ``submitted_at`` never matches (fail-closed). When ``trigger_dt`` is
        ``None`` (invalid or unparseable trigger time) the comparison is
        fail-closed — no review matches, preventing stale reviews from being
        incorrectly accepted.

        **The author gate is what makes the match an answer from THIS bot.** The SHA
        reference establishes which commit a review covers, never who wrote it:
        every bot that reviews the same head names the same SHA, so without the gate
        a re-review awaited for one bot completed on another bot's review. The gate
        is the one :meth:`_match_bot_comment` applies, over the review record's
        ``user`` login (the author field ``fetch_pr_reviews_with_commits`` returns),
        and it runs FIRST — ahead of the SHA, timestamp and refusal tests — so a
        refusal another bot submitted is not recorded in ``refusals`` as this bot's
        either. Fail-closed exactly as the comment arm is: with no ``bot_kind`` there
        is no authorship to gate on and no review matches, and a record whose login
        is absent, unknown or a human's resolves to no ``bot_kind`` and is skipped.

        A refusal this path reaches is APPENDED to ``refusals`` so the caller can
        surface it on the envelope. A skipped refusal is a branchable signal, not a
        silent ``continue`` that degrades into an indistinguishable timeout. The gate
        order bounds which skips reach the record: the authorship, head-reference and
        trigger-time tests run first, so a review any of them drops is skipped with no
        record. The record covers a refusal from THIS bot that names this HEAD and
        post-dates the trigger.
        """
        if not bot_kind or trigger_dt is None:
            return None
        for review in reviews:
            if bot_kind_for_author(review.get('user')) != bot_kind:
                continue
            if not _references_head_sha(str(review.get('commit_sha') or ''), head_sha):
                continue
            submitted_dt = _parse_iso(review.get('submitted_at') or '')
            if submitted_dt is None:
                continue
            if submitted_dt <= trigger_dt:
                continue
            refusal = _ReReviewStrategy._refusal_record(review.get('body') or '', bot_kind, 'review')
            if refusal is not None:
                refusals.append(refusal)
                continue
            return review
        return None

    @staticmethod
    def _match_bot_comment(
        comments: list[dict],
        head_sha: str,
        bot_kind: str | None,
        trigger_dt: datetime | None,
        refusals: list[dict],
        acknowledgments: list[dict] | None = None,
    ) -> dict | None:
        """Return the eligible ``bot_kind`` comment that best evidences ``head_sha``.

        A comment is ELIGIBLE when ALL of the following hold:

        - ``bot_kind`` is set and the comment's author resolves through
          :func:`bot_kind_for_author` to exactly that kind — a human author, or a
          different bot, never matches;
        - it is not an ACKNOWLEDGMENT (:func:`is_acknowledgment_comment`) — a reply
          that only confirms the trigger was received. Such a comment is classified
          ``acknowledged`` and skipped: it post-dates the trigger and names no
          commit, so admitting it would end the await on an unverified answer the
          bot never gave. One posted or edited after ``trigger_dt`` is APPENDED to
          ``acknowledgments`` (when the caller passes the accumulator) as
          ``{source, bot_kind, body}``; an older one is skipped without a record,
          because it acknowledged some earlier command, not this one;
        - the LATER of its ``updated_at`` and ``created_at`` is strictly after
          ``trigger_dt``. Taking the later of the two is what makes an EDITED
          persistent comment count: such a bot updates one comment in place, so
          ``created_at`` stops advancing after the first review;
        - when the bot declares ``issue_comment`` markers in its registry
          ``participation_evidence_markers``
          (:func:`bot_registry.participation_evidence_markers_for`), the body carries
          one of those literals. Such a bot publishes its finished review inside a
          marker, and the same comment carrying none of them is a review that has not
          finished — CodeRabbit's walkthrough, or its summary edited to the in-progress
          state, which names the head SHA as the end of the range under review. A
          marker-less comment the refusal stack and the acknowledgment test left
          unclassified is skipped without a record, so it never ends the wait. A
          bot declaring no marker for the shape is unaffected — every comment of it
          stays eligible on the other gates alone;
        - when one of those literals is a review-coverage marker, it must describe a
          READABLE, FINISHED review — the marker present with an unparseable payload,
          or with a ``kind`` other than ``reviewed``, is skipped without a record
          exactly as a marker-less comment is. Admitting it would end the wait on an
          in-progress summary and publish a decline the bot never made;
        - it is not a refusal notice (:meth:`_refusal_record`) — a "the bot could
          not review" comment is the bot talking about itself, not a completed
          review.

        Among the eligible comments the one whose BODY names ``head_sha``
        (:func:`_body_names_head` — a review-coverage marker decides when present,
        otherwise :func:`_references_head_sha`) is PREFERRED; the first eligible comment is
        the fallback when none does. Returning the first eligible comment outright
        let an earlier comment naming no commit hide a later one naming the
        current HEAD, so ``await_fresh_review`` published
        ``head_sha_verified: false`` for a review that DID verify it. That is the
        same manufactured decline :meth:`_match_review`'s reference recogniser
        exists to prevent — and the one failure on this path that blocks a merge —
        so the two arms guard it alike. The preference decides only WHICH eligible
        comment is returned: every eligibility gate above is unchanged, and a
        refusal is still never selected.

        The gates run in a fixed order. A refusal the stack can READ is classified
        first, an acknowledgment second, the enumerative refusal arm third, and the
        marker gate last. The acknowledgment test runs ahead of the enumerative arm
        because that arm reads a short anchor-less body as a refusal nobody could
        read, which is what an acknowledgment looks like. The marker gate runs after
        the whole refusal stack, so a marker-less refusal is still recorded; it only
        decides whether a comment no arm classified is the bot's answer.

        Fail-closed on every missing input: no ``bot_kind``, no ``trigger_dt``,
        or an unparseable timestamp yields no match. An empty or absent
        ``head_sha`` references nothing (:func:`_references_head_sha` fails closed
        on it), so the preference simply never fires and the first eligible
        comment is returned.

        A refusal this path skips is APPENDED to ``refusals`` for the caller to
        surface when it was WRITTEN AFTER ``trigger_dt`` — the later of its
        ``updated_at`` and ``created_at``, the same instant and the same strict
        comparison that gate an acknowledgment and an eligible answer, and the
        same rule :meth:`_match_review` applies through ``submitted_at``. A refusal
        written at or before the trigger answered some other request: it is
        skipped without a record, so ``refusals`` names only what the bot said to
        THIS trigger and a bot that stays silent after it reads as a timeout, not
        as a refusal. A refusal with no readable timestamp is skipped the same way
        (fail-closed). The scan visits every comment, because the preference has
        to see every eligible one, so a refusal sitting after the selected comment
        is recorded too.

        **This matcher decides WHETHER the bot answered; it does not decide whether
        the answer verified the HEAD.** Unlike :meth:`_match_review` — where the SHA
        reference is a MATCH condition — the comment arm's VERDICT is settled
        afterwards, by :func:`_verifies_head_sha`, off the matched record's body; the
        preference above only chooses among comments that are already eligible. The
        asymmetry is deliberate and load-bearing: making the reference a match
        condition here would turn a genuine incremental-review DECLINE (the bot
        answered, naming no commit) back into a bare timeout, erasing the one
        observation the ``declined`` member exists to record. So the await still
        completes on the answer, and the envelope reports how strong that answer was.
        """
        if not bot_kind or trigger_dt is None:
            return None
        answer_markers = bot_registry.participation_evidence_markers_for(bot_kind, 'issue_comment')
        eligible: list[dict] = []
        for comment in comments:
            if bot_kind_for_author(comment.get('author')) != bot_kind:
                continue
            body = comment.get('body') or ''
            refusal = _ReReviewStrategy._refusal_record(body, bot_kind, 'issue_comment')
            stamps = [
                dt
                for dt in (_parse_iso(comment.get('updated_at') or ''), _parse_iso(comment.get('created_at') or ''))
                if dt is not None
            ]
            # ONE instant gates all three records this loop can produce — a refusal,
            # an acknowledgment, an eligible answer. A comment written at or before
            # the trigger answered something else, and one with no readable
            # timestamp cannot be placed after it.
            written_after_trigger = bool(stamps) and max(stamps) > trigger_dt
            # A refusal the stack could READ outranks an acknowledgment: it is
            # positive evidence the bot declined, so it is classified first and is
            # never an eligible answer. The enumerative arm is the exception — it
            # reads a short anchor-less body as a refusal nobody could read, which is
            # exactly what an acknowledgment looks like — so the acknowledgment test
            # runs ahead of that one arm. This is the same order the filing
            # pre-filter applies.
            if refusal is not None and refusal['layer'] != REFUSAL_LAYER_ENUMERATIVE:
                if written_after_trigger:
                    refusals.append(refusal)
                continue
            if is_acknowledgment_comment(body, bot_kind):
                if acknowledgments is not None and written_after_trigger:
                    acknowledgments.append(
                        {'source': 'issue_comment', 'bot_kind': bot_kind, 'body': _body_excerpt(body)}
                    )
                continue
            if refusal is not None:
                if written_after_trigger:
                    refusals.append(refusal)
                continue
            # A bot that declares an `issue_comment` verdict marker publishes its
            # answer only inside that marker, so a comment without it — the
            # walkthrough, or the summary edited to its in-progress state — is not
            # the answer. It is skipped without a record: every refusal arm has
            # already declined it and it is no acknowledgment, so there is nothing
            # to report about it. Running the gate after the refusal stack keeps a
            # marker-less refusal recorded rather than silently skipped.
            if not _admits_answer(body, answer_markers):
                continue
            if written_after_trigger:
                eligible.append(comment)
        if not eligible:
            return None
        return next(
            (c for c in eligible if _body_names_head(str(c.get('body') or ''), head_sha)),
            eligible[0],
        )


# One generic strategy instance per registered bot_kind, each parameterized by
# that bot's trigger comment loaded from the registry. Built from data — there is
# no per-bot class and no hard-coded bot list.
_STRATEGIES: dict[str, _ReReviewStrategy] = {
    bot_kind: _ReReviewStrategy(
        bot_registry.trigger_comment(bot_kind),
        bot_kind,
        bot_registry.escalated_trigger_comment(bot_kind),
    )
    for bot_kind in bot_registry.bot_kinds()
}

# Map a GitHub review-author login to its canonical ``bot_kind`` key, DERIVED
# from the registry (each bot's ``author_login`` in its standards doc). The login
# is the bot's account name (e.g. ``coderabbitai``, ``sourcery-ai``); the
# ``bot_kind`` is the registry key those accounts resolve to. This is the single
# source of truth for the login -> bot_kind correspondence — producers
# (``github_pr.py`` comments-stage) import ``bot_kind_for_author`` rather than
# inline-copying the mapping.
_AUTHOR_LOGIN_TO_BOT_KIND: dict[str, str] = bot_registry.login_to_bot_kind()


def resolve_strategy(bot_kind: str) -> _ReReviewStrategy | None:
    """Resolve a strategy by ``bot_kind``; None for an unknown key."""
    return _STRATEGIES.get(bot_kind)


def bot_kind_for_author(author_login: str | None) -> str | None:
    """Resolve a review-author login to its canonical ``bot_kind`` key.

    Returns the ``bot_kind`` (one of :data:`BOT_KINDS`) for a known reviewer-bot
    login, or ``None`` for a human author or any login not in the registry. The
    lookup is case-insensitive to tolerate login-casing drift; the bot-account
    suffix ``[bot]`` (present on some GraphQL author logins) is stripped before
    matching.
    """
    if not author_login:
        return None
    normalized = author_login.lower()
    if normalized.endswith('[bot]'):
        normalized = normalized[: -len('[bot]')]
    return _AUTHOR_LOGIN_TO_BOT_KIND.get(normalized)


def _qualifying_review_on_record(pr_number: int | str, bot_kind: str) -> bool | None:
    """Whether ``bot_kind`` holds a qualifying review on this pull request.

    The done rule's read, and the one question it asks: is a FINISHED review by this
    bot on record here AT ALL — never whether that review covers the current head.
    The test is the producer's own ``finished_review_bots`` test, asked through the
    ONE reader (:func:`_github_pr.is_finished_review`) so this chokepoint, the
    producer and the runbook lane's ``review-gate --required-reviewer`` check cannot
    answer a formal review differently:

    - a ``review_body`` counts with the commit it reviewed, or with a readable
      finished coverage marker that names one;
    - an ``issue_comment`` counts with a readable finished coverage marker that
      names a covered commit;
    - a refusal submitted as a review object counts only when it also carries a
      readable finished marker that NAMES a commit;
    - a comment in a shape the bot does not publish is not evidence for it.

    A marker-bearing comment that is NOT a finished review — an unreadable payload, a
    non-``reviewed`` kind, a marker naming no commit — is admitted participation
    EVIDENCE but not a review, so it must never suppress the first trigger. Neither
    does an inline comment on its own: it is a line comment BY a review, and the
    review it belongs to carries the artifact this test reads. The head-bound
    ``review_coverage_verdict`` is deliberately NOT consulted: it answers "does this
    review cover the current head", which is the currency question this rule removes.

    Three answers, matching the fetch's own: ``True`` when a finished review exists,
    ``False`` when the bot published none, and ``None`` when the pull request's
    history could not be read IN FULL — a failed fetch, or a successful one whose
    connection was capped (``complete: false``), because a review may sit in the part
    that was not read. ``None`` is the caller's fail-open to the pre-existing path for
    a POST decision — never a claim that no review exists.
    """
    envelope = _github.fetch_pr_comments_data(int(pr_number))
    if envelope.get('status') != 'success':
        return None
    if envelope.get('complete') is not True:
        return None
    for comment in envelope.get('comments') or []:
        if not isinstance(comment, dict):
            continue
        if bot_kind_for_author(comment.get('author')) != bot_kind:
            continue
        if is_finished_review(comment, bot_kind):
            return True
    return False


# ---------------------------------------------------------------------------
# Registered trigger-comment recognizer (shared with the producer pre-filter)
# ---------------------------------------------------------------------------
#
# Every bot's re-review trigger comment — the exact string ``_ReReviewStrategy``
# posts to request a fresh review — is a registered value in the registry
# (``bot_registry.trigger_comment`` over ``bot_registry.bot_kinds``). The
# producer pre-filter (``github_pr.fetch_findings``) drops a surviving comment
# whose whitespace-stripped body EQUALS one of these registered triggers: such a
# comment is a pipeline-authored re-review request this workflow itself posted,
# never reviewer feedback. Recognition and posting therefore DERIVE from the same
# registry source — a trigger string added to a ``standards/{bot_kind}.md`` doc
# is both posted and recognised with no second code edit. Empty triggers (a bot
# that declares none) are excluded so a whitespace-only body never matches.
#
# A bot's ``escalated_trigger_comment`` is a registered trigger too: this workflow
# posts it through the same call, so it is recognised here for the same reason and
# is never filed as reviewer feedback.
_REGISTERED_TRIGGER_COMMENTS: frozenset[str] = frozenset(
    trigger.strip()
    for bot_kind in bot_registry.bot_kinds()
    for trigger in (bot_registry.trigger_comment(bot_kind), bot_registry.escalated_trigger_comment(bot_kind))
    if trigger.strip()
)


def is_registered_trigger_comment(body: str) -> bool:
    """Return True when ``body`` is exactly a registered bot re-review trigger.

    The comment body is whitespace-stripped and compared for EQUALITY (not
    substring containment) against :data:`_REGISTERED_TRIGGER_COMMENTS`. An exact
    match means the comment is a pipeline-authored re-review request this workflow
    posted — noise for the pre-merge finding pass, not reviewer feedback.
    Substring matching is deliberately avoided so a genuine review comment that
    merely quotes a trigger string is not misclassified.
    """
    return body.strip() in _REGISTERED_TRIGGER_COMMENTS


# ---------------------------------------------------------------------------
# Registered acknowledgment recognizer (shared with the producer pre-filter)
# ---------------------------------------------------------------------------
#
# A bot may answer its trigger with a comment that only confirms the command was
# RECEIVED. Which bodies those are is registry data — each bot's
# ``acknowledgment_patterns`` — so the re-review matcher above and the producer
# pre-filter (``github_pr._is_obvious_noise``) both recognise the class through
# the one function below, exactly as they share the trigger recognizer.


def _collapse_whitespace(text: str) -> str:
    """Return ``text`` with every whitespace run collapsed to one space, ends stripped."""
    return ' '.join(text.split())


def _normalise_acknowledgment_text(text: str) -> str:
    """Return ``text`` whitespace-collapsed and case-folded — the one comparison form.

    Both sides of the acknowledgment comparison pass through this function, the
    registry literals and the comment body alike, so neither line breaks nor letter
    case can decide the match.
    """
    return _collapse_whitespace(text).casefold()


def _acknowledgment_patterns(bot_kind: str) -> frozenset[str]:
    """Return ``bot_kind``'s acknowledgment literals, normalised for comparison.

    Every registry-sourced entry is whitespace-collapsed and case-folded
    (:func:`_normalise_acknowledgment_text`), and an entry that is empty afterwards
    is dropped, so a doc carrying a stray space or a blank item cannot make the
    empty string — which every body contains — an acknowledgment. Read on each call
    rather than cached at import: the registry is an in-memory index, and a
    per-call read keeps this recogniser and the accessor it reads from answering
    alike.
    """
    return frozenset(
        normalised
        for normalised in (
            _normalise_acknowledgment_text(entry)
            for entry in bot_registry.acknowledgment_patterns(bot_kind)
            if isinstance(entry, str)
        )
        if normalised
    )


def is_acknowledgment_comment(body: str, bot_kind: str | None) -> bool:
    """Return True when ``body`` is ``bot_kind``'s acknowledgment of a command.

    An acknowledgment confirms a command was received — the review that was asked
    for has started, or has ended. It is neither the bot's answer to the request nor
    review feedback, so the re-review matcher never returns it as the match and the
    producer never files it as a finding. See
    ``automatic-review/standards/bot-participation-contract.md`` § "An
    acknowledgment is not an answer".

    The test is substring containment of a declared literal, with BOTH sides
    whitespace-collapsed and case-folded (:func:`_normalise_acknowledgment_text`).
    Whitespace, because the literal arrives inside a disclosure wrapper and beside a
    trailing note, and how the provider breaks those lines must not decide the
    match. Case, because the bot capitalises the same reply differently by command:
    CodeRabbit answers ``@coderabbitai full review`` with "Full review triggered." /
    "Full review finished.", which the declared "Review triggered" / "Review
    finished" literals missed under a case-sensitive test — so both replies were
    filed as findings and were eligible answers in the re-review matcher. It is
    scoped to the bot that declared the literal — the caller passes the ``bot_kind``
    the comment's author resolved to — so a human, or another bot, quoting the phrase
    is never an acknowledgment.

    ``False`` for an absent ``bot_kind`` and for a bot that declares no
    ``acknowledgment_patterns``: nothing is classified an acknowledgment on the
    strength of a literal nobody declared.

    Accepted tradeoff: a genuine comment from the same bot that quotes a declared
    literal, in any letter case, is classified an acknowledgment too. The literals
    are the bot's own command-reply wording rather than phrasing a review uses, and
    the match stays scoped to that bot's own comments, which is what keeps the
    tradeoff narrow even with case ignored.
    """
    if not bot_kind:
        return False
    patterns = _acknowledgment_patterns(bot_kind)
    if not patterns:
        return False
    normalised = _normalise_acknowledgment_text(body)
    return any(pattern in normalised for pattern in patterns)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def cmd_recovery_action(args: argparse.Namespace) -> dict:
    """``recovery-action`` — DERIVE which recovery a detected refusal arms.

    A pure read over the bot registry plus the caller's own observations; it
    touches no PR, claims no window, and posts nothing. ⛔ It is a SELECTION the
    workflow makes, never a guard: the unbypassable posture is the one
    :meth:`_ReReviewStrategy.request_fresh_review` enforces at the trigger
    chokepoint, and skipping this verb bypasses nothing.
    """
    window_expired = None if args.window_expired is None else args.window_expired == 'true'
    # The three no-unreviewed-commit inputs are read defensively, so a
    # direct-Namespace caller that predates them resolves exactly as an omitted
    # flag does: an empty condition, and two unobserved inputs.
    verdict = resolve_recovery_action(
        args.bot_kind,
        cause=args.cause or '',
        condition=getattr(args, 'condition', None) or '',
        quota_scope=getattr(args, 'quota_scope', None) or '',
        review_on_record=getattr(args, 'review_on_record', None) or '',
        pending_findings=getattr(args, 'pending_findings', None),
        window_expired=window_expired,
        attempts_remaining=args.attempts_remaining,
        # Absent reads as NOT held, which keeps the exhausted arm active — the
        # conservative direction, since it escalates rather than triggers.
        attempt_held=args.attempt_held == 'true',
        # Read defensively, like the inputs above. Absent reads as NOT stale, so
        # a caller that forwards nothing gets the derivation it got before.
        notice_stale=getattr(args, 'notice_stale', None) == 'true',
        # The producer's finished-review observation: `true` only when the bot is in
        # finished_review_bots[]. Absent reads as UNOBSERVED (None), and the done rule
        # requires a positive observation, so an older caller keeps every arm it had.
        finished_review=None if getattr(args, 'finished_review', None) is None else args.finished_review == 'true',
    )
    return {'status': 'success', 'operation': 'recovery_action', **verdict}


def cmd_re_review(args: argparse.Namespace) -> dict:
    """Resolve the strategy, request a fresh review, then await it for HEAD.

    With ``--escalated`` the request posts the bot's registry
    ``escalated_trigger_comment`` instead of its ordinary trigger; the await that
    follows is the same one, since a whole-changeset review of the current HEAD is
    matched exactly as an incremental one is. The return carries ``escalated`` so a
    reader of the envelope can tell which command was sent.
    """
    strategy = resolve_strategy(args.bot_kind)
    if strategy is None:
        return make_error('re_review', f'Unknown bot_kind: {args.bot_kind}. Must be one of {BOT_KINDS}')

    # A `refused` return from the trigger guard propagates verbatim: the caller
    # branches on `status` / `reason`, and nothing was posted or awaited.
    # Read defensively: a direct-Namespace caller that predates the flag posts the
    # ordinary trigger, exactly as omitting `--escalated` does.
    escalated = bool(getattr(args, 'escalated', False))
    request_result = strategy.request_fresh_review(
        args.pr_number, args.push_time, plan_id=args.plan_id, escalated=escalated
    )
    if request_result.get('status') != 'success':
        return request_result

    trigger_time = request_result['trigger_time']
    await_result = strategy.await_fresh_review(
        args.pr_number,
        args.head_sha,
        trigger_time,
        bot_kind=args.bot_kind,
        timeout=args.timeout,
    )
    if await_result.get('status') != 'success':
        # ⛔ The trigger WAS posted. An await failure (a fetch error, a timeout that
        # surfaced as an error) says nothing about the post, so the caller must not
        # read this envelope as "nothing was posted": preserving the fact here is what
        # stops a recovery pass from posting a duplicate trigger while the first
        # request may still be running.
        return {
            **await_result,
            'bot_kind': args.bot_kind,
            'escalated': escalated,
            'trigger_posted': True,
            'trigger_time': trigger_time,
        }

    await_result['bot_kind'] = args.bot_kind
    await_result['escalated'] = escalated
    await_result['trigger_posted'] = True
    await_result['trigger_time'] = trigger_time
    return await_result


def main() -> int:
    project_dir, remaining = extract_routing_args(sys.argv[1:])
    sys.argv = [sys.argv[0], *remaining]
    if project_dir is not None:
        set_default_cwd(project_dir)

    parser = argparse.ArgumentParser(
        description='GitHub bot_kind-keyed re-review strategy registry', allow_abbrev=False
    )
    subparsers = parser.add_subparsers(dest='command', required=True)

    re_review = subparsers.add_parser(
        're-review', help='Request and await a fresh bot review for the current HEAD', allow_abbrev=False
    )
    re_review.add_argument('--pr-number', type=int, required=True, help='PR number')
    re_review.add_argument('--bot-kind', choices=BOT_KINDS, required=True, help='Reviewer bot identity key')
    re_review.add_argument('--head-sha', required=True, help='Current HEAD SHA the fresh review must match')
    re_review.add_argument(
        '--push-time',
        required=True,
        help='ISO-8601 push time (retained for routing uniformity; every registered bot posts an explicit trigger comment)',
    )
    re_review.add_argument(
        '--timeout',
        type=int,
        default=DEFAULT_CI_TIMEOUT,
        help=f'Seconds to await the fresh review before timing out (default: {DEFAULT_CI_TIMEOUT})',
    )
    re_review.add_argument(
        '--escalated',
        action='store_true',
        help=(
            "Post the bot's registry escalated_trigger_comment (the whole-changeset review "
            'command) instead of its ordinary trigger. Refused, with nothing posted, into an '
            'open rate window, when the bot declares no such command, and when the command '
            "is already on the PR after the bot's newest comment"
        ),
    )
    re_review.add_argument('--plan-id', help='Plan identifier (accepted for routing uniformity)')

    recovery = subparsers.add_parser(
        'recovery-action',
        help='Derive which recovery a detected refusal arms, from the bot registry',
        allow_abbrev=False,
    )
    # Deliberately NOT `choices=BOT_KINDS`: an unregistered token must reach the
    # derivation and fail closed to `escalate_not_awaitable` with the live kind
    # set published beside it, which is the answer an operator holding a stale
    # config token needs. An argparse rejection would replace that verdict with
    # exit 2 and name no remedy.
    recovery.add_argument('--bot-kind', required=True, help='Registry bot_kind whose refusal is being recovered')
    recovery.add_argument(
        '--cause',
        # The accepted set IS `refusal_cause()`'s codomain, so it is spelled with
        # that function's own constants rather than re-literalled here.
        choices=(REFUSAL_CAUSE_SIZE, REFUSAL_CAUSE_QUOTA),
        help=(
            "The refusal's observed cause; 'size' resolves escalate_structural and dominates "
            'the class. OMIT it when unobserved (reads as an empty cause) — a refusal no arm '
            'of the recognition stack could read is a modelled state, not a hypothetical'
        ),
    )
    recovery.add_argument(
        '--quota-scope',
        dest='quota_scope',
        # The accepted set IS `refusal_quota_scope()`'s codomain.
        choices=REFUSAL_QUOTA_SCOPES,
        help=(
            "Which limit the refusal names, from the producer's `quota_scope` field; 'account' "
            'resolves escalate_not_awaitable where close-and-reopen would otherwise be chosen, '
            'because a new PR number cannot reset an account-wide allowance. OMIT it when '
            'unobserved (reads as the per-PR default, which keeps the existing recovery)'
        ),
    )
    recovery.add_argument(
        '--condition',
        # The accepted set IS `refusal_condition()`'s codomain, read from the
        # shared vocabulary rather than re-literalled here.
        choices=REFUSAL_CONDITIONS,
        help=(
            "The refusal record's `condition`; 'no_unreviewed_commit' is resolved before the "
            'cause and the class and never claims a window. OMIT it when unobserved (reads as '
            'an empty condition, which takes the rate-limit derivation)'
        ),
    )
    recovery.add_argument(
        '--review-on-record',
        # The accepted set IS the selector's own vocabulary, not a second copy of it.
        choices=REVIEW_ON_RECORD_STATES,
        help=(
            "Where this bot's review stands for the merge candidate: 'credited' (named in "
            "participated_bots), 'stale' (named only in stale_participation_bots), 'undecidable' "
            '(named in undecidable_participation_bots, or in none of the three lists while '
            "fetch_complete is false) or 'absent' (in none of the three lists on a complete "
            "fetch). 'undecidable' resolves unmeasured and never the posting arm. Read for "
            "condition 'no_unreviewed_commit', and by the stale-notice arm, where 'absent' "
            'resolves trigger_stale_notice instead of settle_stale_notice; OMIT it when '
            'unobserved (reads as unmeasured, and a stale notice then settles)'
        ),
    )
    recovery.add_argument(
        '--pending-findings',
        type=int,
        help=(
            "How many of this bot's findings are still pending. Read only for condition "
            "'no_unreviewed_commit'; OMIT it when unobserved (reads as unmeasured)"
        ),
    )
    recovery.add_argument(
        '--window-expired',
        choices=('true', 'false'),
        help='The `expired` field from `merge_lock rate-window check`; OMIT it when unobserved (reads as unmeasured)',
    )
    recovery.add_argument(
        '--attempts-remaining',
        type=int,
        help='The `attempts_remaining` field from the same read; OMIT it when unobserved (reads as unmeasured)',
    )
    recovery.add_argument(
        '--attempt-held',
        choices=('true', 'false'),
        help=(
            "Pass 'true' when a `rate-window claim` for this recovery already SUCCEEDED, so the "
            'attempt is spent and its event is owed. A successful cap-final claim reports '
            'attempts_remaining: 0, and without this the re-consult after the wait would escalate '
            'as exhausted and deliver nothing. OMIT it for a pre-claim budget read, where a zero '
            'genuinely means no further claim is allowed'
        ),
    )
    recovery.add_argument(
        '--notice-stale',
        choices=('true', 'false'),
        help=(
            "The refusal record's `stale` field: 'true' when the window the notice stated had "
            'already elapsed when the notice was read. A stale notice resolves settle_stale_notice '
            'instead of await_window, unless --attempt-held is true or --review-on-record is '
            "'absent' (then trigger_stale_notice within the attempt budget). OMIT it when the "
            'record carries no such field (reads as not stale)'
        ),
    )
    recovery.add_argument(
        '--finished-review',
        choices=('true', 'false'),
        dest='finished_review',
        help=(
            "The producer's finished-review observation: 'true' exactly when the bot is named in "
            'github_pr fetch_findings finished_review_bots[]. A bot declaring '
            'review_complete_after_handling with a review on record and this observation settles '
            '(accept_review_on_record / await_triage) before any cause, window or budget arm. '
            'OMIT it when the observation was not made: the done arm then does not apply.'
        ),
    )
    recovery.add_argument('--plan-id', help='Plan identifier (accepted for routing uniformity)')

    args = parser.parse_args()

    handlers = {'re-review': cmd_re_review, 'recovery-action': cmd_recovery_action}
    result = handlers[args.command](args)
    print(serialize_toon(result, table_separator='\t'))
    return 0


if __name__ == '__main__':
    safe_main(main)()
