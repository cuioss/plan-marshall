#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""GitHub pull-request command handlers.

Holds the ``cmd_pr_*`` / ``cmd_branch_delete`` handler bodies plus the PR-only
non-patched helpers (identifier resolution, viewer-login lookup, safe-merge
delegate/ready-state helpers) and the GraphQL mutation/query constants they use.

Every network primitive and monkeypatch-sensitive helper (``run_gh``,
``run_graphql``, ``check_auth``, ``get_repo_info``, ``view_pr_data``,
``fetch_pr_comments_data``, ``poll_until``, ``_safe_merge_stuck_state_gate``)
lives in the entry module ``github_ops`` and is reached here via ATTRIBUTE
access on the imported ``github_ops`` module at call time. That indirection is
what lets a test's ``monkeypatch.setattr(github_ops, '<name>', ...)`` reach
these handlers unchanged — never ``from github_ops import <name>``, which would
copy the binding and defeat the patch.

**Refusal recognition lives here, and it is a STACK of independent arms rather
than a fixed pair.** This module is the shared home every refusal consumer reads
from, so the arms and the vocabulary that NAMES them
(:data:`REFUSAL_LAYERS`) are defined once here:

- the registry arm — the acting bot's own declared ``refusal_patterns``;
- the structural arm — :func:`_is_rate_limit_notice`, matching a notice by shape
  alone, which is what covers an unregistered or renamed bot;
- the enumerative arm — :func:`_is_unrecognised_refusal`, which recognises that a
  body neither of the others matched is nonetheless not review feedback.

No arm is a superset of another and the list is open: a further arm is added by
extending :data:`REFUSAL_LAYERS` and this paragraph, never by renumbering a count
stated somewhere else.

**The enumerative arm sits at a DIFFERENT pipeline position from the other two,
and that is why it is not folded into the shared** :func:`_is_refusal_notice`
**boolean.** The registry and structural arms are consulted BEFORE the per-bot
``ignore_patterns`` noise filter; the enumerative arm must run AFTER it, because
a bot's own declared clean-review text is short and anchor-less and would
otherwise be read as a refusal. Folding it into the shared boolean would move it
in front of that filter at every one of the boolean's call sites.

**Error direction on a missing input.** The enumerative arm TIGHTENS a predicate,
so the failure it can introduce — withholding a genuine short review — blocks a
merge, while the failure it removes is silent. Every fallible input therefore has
its own named NON-firing branch, and the absent-threshold branch in particular is
non-firing by construction: with no measured threshold the arm never fires, so it
cannot change a verdict.
"""

import argparse
import json
import re
from datetime import UTC, datetime
from urllib.parse import quote

import bot_registry
import github_ops
from ci_base import (
    AUTO_MERGE_ROUTING_NOTE,
    BODY_KIND_PR_CREATE,
    BODY_KIND_PR_EDIT,
    BODY_KIND_PR_REPLY,
    BODY_KIND_PR_THREAD_REPLY,
    LANDING_STATES,
    MERGE_QUEUE_ELIGIBLE_CONFIGURED,
    delete_consumed_body,
    derive_landing_state,
    make_error,
    make_pr_number_handler,
    prepare_body,
    read_and_consume_body,
)
from command_forms import STEWARD_COMMAND
from markdown_fence import fence_marker as _fence_marker

# ---------------------------------------------------------------------------
# Bot-agnostic rate-limit / service-notice detection (any reviewer bot)
# ---------------------------------------------------------------------------
#
# When a reviewer bot is rate-limited (or otherwise cannot review) it posts a
# short status notice IN PLACE OF a review — CodeRabbit's ``Review limit
# reached`` notice, a Sourcery size-limit note, or an arbitrary unknown/renamed
# bot's equivalent. Such a notice carries no actionable feedback, so it files no
# finding — but it is NOT noise: it is positive evidence the bot DECLINED, and
# every consumer must branch on it (see :func:`_is_refusal_notice`). Recognition is
# author-agnostic so it does not hardcode a single bot's comment shape.
#
# The recognizer is two-part for precision, applied uniformly to any bot: it
# requires BOTH (a) a LIMIT-EXCEEDED STATEMENT — an explicit "<limit>
# exceeded/reached/hit" or "exceeded the limit for the number of ..." body
# sentence — AND (b) a NOTICE SHAPE — a status-notice presentation (a GitHub
# alert callout, a markdown heading whose leading text IS the limit phrase, or a
# "review will resume / try again / posted in place of a review" service tail).
# Requiring both signals conjunctively is load-bearing
# for precision: a genuine review comment that merely mentions "rate limit" in
# prose — without a limit-EXCEEDED statement AND without a notice shape — is
# never misclassified as a refusal. The verbs are notice-voiced ("exceeded",
# "reached") rather than review-voiced ("exceeds", "may exceed"), so a review
# discussing a rate limit stays a finding.
_RATE_LIMIT_PHRASE = (
    r'(?:rate[\s-]?limit(?:ed|s)?'
    r'|(?:weekly|daily|monthly|hourly|usage|review|request|api)(?:[\s-]\w+){0,2}[\s-]limits?)'
)

# (a) LIMIT-EXCEEDED STATEMENT — the notice's "you hit a limit" sentence.
_RATE_LIMIT_EXCEEDED_MARKERS: tuple[re.Pattern[str], ...] = (
    # A real observed notice phrasing: the limit statement spelled out as a
    # sentence rather than as "<limit> exceeded", which the next marker catches.
    re.compile(r'exceeded the limit for the number of', re.IGNORECASE),
    # "<limit> [has been|is|was] exceeded/reached/hit" — the limit phrase bound
    # tightly to a notice-voiced past-tense verb. "exceeds" / "may exceed"
    # (review voice) deliberately does NOT match.
    re.compile(
        rf'\b{_RATE_LIMIT_PHRASE}\s+(?:has\s+been\s+|is\s+|was\s+)?(?:exceeded|reached|hit)\b',
        re.IGNORECASE,
    ),
    # "reached/hit your <limit>" — the bot addressing the account's quota.
    re.compile(
        rf'\b(?:exceeded|reached|hit)\s+(?:your|the|its|our|my)\s+(?:\w+\s+){{0,3}}?{_RATE_LIMIT_PHRASE}\b',
        re.IGNORECASE,
    ),
)

# (b) NOTICE SHAPE — the "posted in place of a review" presentation.
_RATE_LIMIT_NOTICE_SHAPE_MARKERS: tuple[re.Pattern[str], ...] = (
    # GitHub alert callout (``> [!WARNING]`` etc.) — status-notice presentation.
    re.compile(r'>\s*\[!(?:WARNING|CAUTION|IMPORTANT|NOTE|TIP)\]', re.IGNORECASE),
    # Markdown heading whose leading text IS the rate/usage-limit phrase (only a
    # short emoji/symbol prefix allowed before it), e.g. ``## Rate limit
    # exceeded`` / ``### Weekly review limit reached``. A heading about something
    # else does not match.
    re.compile(rf'#{{1,6}}\s+\W{{0,4}}{_RATE_LIMIT_PHRASE}\b', re.IGNORECASE),
    # Service-notice tail: the review is deferred/skipped and will resume.
    re.compile(
        r'\b(?:will\s+resume|resets?\s+(?:at|in|on)|try\s+again\s+(?:in|later|after)'
        r'|in\s+place\s+of\s+a\s+review|posted\s+in\s+place'
        r'|unable\s+to\s+(?:complete|review|generate)|paused\s+(?:the\s+)?review)\b',
        re.IGNORECASE,
    ),
)


def _is_rate_limit_notice(body: str) -> bool:
    """Return True when a comment ``body`` is a bot-agnostic rate-limit / service notice.

    Detects a rate-limit / service notice a reviewer bot posts in place of a
    review, independent of author. Requires BOTH a LIMIT-EXCEEDED statement
    (:data:`_RATE_LIMIT_EXCEEDED_MARKERS`) AND a NOTICE-SHAPE signal
    (:data:`_RATE_LIMIT_NOTICE_SHAPE_MARKERS`), so a notice is recognized by its
    structural signature with no author-specific literal.

    **This is the STRUCTURAL arm of the refusal-recognition stack, not its primary
    surface.** It covers an unknown / unregistered bot, and a phrasing not yet
    captured in the data layer whose PRESENTATION is still notice-shaped. A
    *registered* bot's OBSERVED refusal text belongs in that bot's
    ``automatic-review/standards/{bot_kind}.md`` ``refusal_patterns`` — a data
    record, not a regex.

    ``refusal_patterns`` is deliberately a DEDICATED field, never a reuse of
    ``ignore_patterns``: ``ignore_patterns`` lists the routine sections a bot emits
    on a *successful* review (no-op review lines, learning notices), so matching
    refusals against it would classify ordinary successful reviews as refusals. The
    two lists answer different questions. See
    ``automatic-review/standards/bot-participation-contract.md``.

    Every refusal-recognition site (``_is_refusal_notice``, which
    ``github_pr.cmd_fetch_findings`` reads, and :func:`refusal_layers`, which
    :func:`_detect_rate_limited_bots` reads and that boolean is derived from,
    plus ``github_re_review._match_bot_comment`` and
    ``github_re_review._match_review``) is expected to consult this structural arm
    ALONGSIDE the registry data arm and the other arms of the stack — see
    :data:`REFUSAL_LAYERS` for the arms currently defined. No arm is a superset of
    another, and a refusal recognized here but absent from the registry is a signal
    that the bot's ``refusal_patterns`` need the observed phrasing added. A refusal
    that reaches NONE of the arms consulted before the noise filter is picked up
    later by the enumerative arm (:func:`_is_unrecognised_refusal`), which runs at a
    different pipeline position — see this module's docstring.

    Precision is load-bearing: a genuine review comment that merely mentions a
    rate limit in prose (no limit-exceeded statement, no notice shape) is not
    matched.
    """
    if not body:
        return False
    has_exceeded = any(marker.search(body) for marker in _RATE_LIMIT_EXCEEDED_MARKERS)
    has_shape = any(marker.search(body) for marker in _RATE_LIMIT_NOTICE_SHAPE_MARKERS)
    return has_exceeded and has_shape


def _is_refusal_notice(body: str, bot_kind: str | None = None) -> bool:
    """Return True when ``body`` is a REFUSAL to review — by registry data or by shape.

    The recognition seam every refusal consumer reads BEFORE the per-bot
    ``ignore_patterns`` noise filter. It consults the arms of the stack that are
    answerable at that position — no arm being a superset of another is why more
    than one is consulted at all:

    - **Registry data layer** — the bot's own ``refusal_patterns`` from
      ``automatic-review/standards/{bot_kind}.md``. Load-bearing rather than
      redundant: Sourcery's observed refusal ("your pull request is larger than the
      review limit of …") is invisible to the structural layer, because "larger
      than the review limit of" is a comparison, not an "exceeded / reached / hit"
      statement.
    - **Structural last-resort layer** — :func:`_is_rate_limit_notice`, recognizing
      a notice by shape alone, which is what covers an unregistered or renamed bot
      and a notice-shaped phrasing not yet filed in the registry.

    **This boolean's contract is exactly "did an arm answerable BEFORE the noise
    filter recognise this body?" — not "is this body a refusal?".** A refusal no arm
    here matched is recognised later by the enumerative arm
    (:func:`_is_unrecognised_refusal`), which cannot run at this position; see this
    module's docstring for why. A caller that needs the whole stack must consult
    both seams, and a ``False`` from this function is therefore never on its own
    evidence that the bot reviewed.

    ``refusal_patterns`` is deliberately NOT ``ignore_patterns``: the latter lists
    the routine sections of a *successful* review, so reading it here would report
    every reviewing bot as refusing.

    **A refusal is positive evidence of NON-participation, never noise.** Callers
    MUST branch on it — surfacing the refusing bot so the completeness / quorum
    layer sees a refusal member — rather than drop it. That member is derived by
    ``automatic-review/scripts/review_completeness.py``, which maps the bot's
    declared ``rate_limit_class`` by DEFAULT and applies two per-refusal overrides on
    top of it (a diff-size ceiling, and a refusal no recognition arm matched); the
    mapping is that module's to state, and is deliberately not restated as a fixed
    correspondence here. Dropping the refusal is precisely what let a PR whose every
    required reviewer refused report a clean, complete review with substantively
    zero review coverage.

    **DERIVED from :func:`refusal_layers`, never a parallel implementation.** That
    function is the provenance seam reporting WHICH arms fired; this boolean is its
    "did any of them?" projection. Deriving rather than duplicating is what stops
    the two drifting into disagreement about what counts as a refusal — a drift
    that would be invisible precisely because each reads correctly on its own.
    """
    return bool(refusal_layers(body, bot_kind))


# ---------------------------------------------------------------------------
# The refusal-recognition layer vocabulary — ONE definition, read by every
# consumer that reports WHICH arm recognised a refusal
# ---------------------------------------------------------------------------
#
# ``github_re_review._refusal_record`` reports the arm that fired so a reader can
# tell a registry-declared refusal from one recognised by shape alone,
# :func:`_detect_rate_limited_bots` reports it on every ``rate_limited_bots[]``
# record, and ``github_pr.cmd_fetch_findings`` reports the same vocabulary on the
# record it emits for a refusal no earlier arm matched. All three read these names
# from here, so the records are directly comparable and there is exactly one place
# a new arm is named.
#
# The two spellings below are part of the stored-envelope CONTRACT: every recorded
# refusal and every assertion comparing against one uses these exact values, so a
# rename would silently re-read old records as an arm nobody names.

#: The acting bot's own declared ``refusal_patterns`` matched the body.
REFUSAL_LAYER_REGISTRY = 'registry_refusal_patterns'

#: :func:`_is_rate_limit_notice` matched the body by its notice SHAPE alone.
REFUSAL_LAYER_STRUCTURAL = 'structural_fallback'

#: :func:`_is_unrecognised_refusal` matched — no earlier arm recognised the body,
#: but it is not review feedback either. Carries strictly LESS information than the
#: other two: it says the stack failed to read the notice, not what the notice said.
REFUSAL_LAYER_ENUMERATIVE = 'enumerative_unrecognised'

#: The arms currently defined, in the order they are consulted. Consumers that
#: iterate or validate layer values MUST derive their population from this tuple
#: rather than restating the members, so adding an arm cannot leave a consumer
#: silently iterating a stale, shorter set.
REFUSAL_LAYERS = (
    REFUSAL_LAYER_REGISTRY,
    REFUSAL_LAYER_STRUCTURAL,
    REFUSAL_LAYER_ENUMERATIVE,
)


def refusal_layers(body: str, bot_kind: str | None = None) -> list[str]:
    """Return EVERY pre-noise-filter arm that recognises ``body``, in consult order.

    The provenance seam beside :func:`_is_refusal_notice`. The boolean answers
    *whether* an arm recognised the body and necessarily collapses the arms
    together; this reports WHICH ones did, so a caller can tell a registry-declared
    refusal from one recognised by shape alone — and, crucially, can see when the
    two DISAGREE.

    **Disagreement is the observable this seam exists to expose.** A body the
    structural arm recognises while the acting bot's own ``refusal_patterns`` do
    NOT is a bot whose declared wording has DRIFTED: the notice is still being
    caught, but only by the shape-based last resort, so the registry record is
    stale and the next rewording may fall through both arms and be filed as review
    feedback. That is invisible to the boolean, which returns the same ``True``
    whether one arm fired or both.

    Scope matches the boolean's EXACTLY — only the arms answerable BEFORE the
    per-bot ``ignore_patterns`` noise filter. The enumerative arm
    (:func:`_is_unrecognised_refusal`) runs at a different pipeline position and is
    deliberately absent here; see this module's docstring for why it cannot be
    folded in. Its name is still part of :data:`REFUSAL_LAYERS`, so a consumer
    validating a layer value against that vocabulary stays correct.

    Returns ``[]`` when no arm here recognises the body — the same information the
    boolean's ``False`` carries, and never a claim that the body is review
    feedback.

    The REGISTRY arm matches case-insensitively. A bot's registered phrases are
    written in sentence case, and the same notice reworded in another case is the
    same refusal: a case-sensitive test files a notice in another case as review
    feedback, reading a bot that answered a quota question in capitals as a bot that
    had reviewed. Both arms are decided here, once, because every refusal consumer
    reads this function.
    """
    if not body:
        return []
    folded = body.casefold()
    layers: list[str] = []
    if bot_kind and any(marker.casefold() in folded for marker in bot_registry.refusal_patterns(bot_kind)):
        layers.append(REFUSAL_LAYER_REGISTRY)
    if _is_rate_limit_notice(body):
        layers.append(REFUSAL_LAYER_STRUCTURAL)
    return layers


# ---------------------------------------------------------------------------
# The commit recogniser — ONE definition, read by every consumer that looks for a
# commit reference in bot-written text
# ---------------------------------------------------------------------------
#
# A commit reference is recognised WHEREVER the text carries it: as a bare token, or
# sitting inside a ``…/commit/{sha}`` permalink. Both name the same commit.
#
# The surrounding-character guards keep the extraction from reading a SLICE of a
# longer alphanumeric run as a commit id, so a 64-hex digest yields no spurious
# 40-character prefix.
#
# The recogniser admits abbreviated runs (7 to 40 characters) because its EQUALITY
# consumers compare each token against a caller-supplied id of whatever length the
# provider handed over. A consumer that asks "does this text name a commit AT ALL?"
# must not read an abbreviated run that way — see :func:`named_commits`.
_COMMIT_TOKEN = re.compile(r'(?<![0-9A-Za-z])[0-9a-fA-F]{7,40}(?![0-9A-Za-z])')

#: Length of a full commit id. Only a token of this length NAMES a commit on its own.
_FULL_COMMIT_ID_LENGTH = 40


def commit_tokens(text: str) -> list[str]:
    """Return every commit-shaped token in ``text``, lower-cased, in order of appearance.

    The single commit recogniser. ``github_re_review._references_head_sha`` and
    :func:`bot_claimed_sha_matches_head` both read through it, so the two cannot
    disagree about where a commit id may sit.

    A token here is commit-SHAPED, nothing more: a seven-digit number is hex-shaped
    too. Every consumer therefore compares the tokens for EQUALITY against a commit it
    already holds, or narrows them with :func:`named_commits`.
    """
    return [token.lower() for token in _COMMIT_TOKEN.findall(text or '')]


def named_commits(text: str) -> list[str]:
    """Return the FULL commit ids ``text`` names, lower-cased, in order of appearance.

    The narrowing of :func:`commit_tokens` for the one question equality cannot
    answer: does this text name a commit at all? Only a full-length id counts. An
    abbreviated run is not evidence of a commit reference — a run id, a line count or
    a byte size of seven or more digits is hex-shaped — and reading one as a named
    commit would report a review stale on the strength of a number.
    """
    return [token for token in commit_tokens(text) if len(token) == _FULL_COMMIT_ID_LENGTH]


def bot_claimed_sha_matches_head(body: str, head_sha: str) -> bool:
    """Return True when a commit ``body`` names equals the merge HEAD.

    The comparison is against the commit the bot says it reviewed — a bare id or a
    ``.../commit/{sha}`` permalink in the comment body — never against comment
    timestamps. A force-push after a bot review therefore does not credit the older
    review as current, while a review naming the current HEAD keeps its credit. Text
    carrying no commit token makes no claim, and no claim is never a match.

    Equality, never prefix: a token that merely shares a leading run with
    ``head_sha`` does not match.
    """
    if not body or not head_sha:
        return False
    candidate = head_sha.strip().lower()
    if not candidate:
        return False
    return candidate in commit_tokens(body)


#: The coverage marker a review bot's summary carries its own reviewed-commit claim
#: in, and the ``kind`` that makes it a FINISHED review. The marker is an HTML
#: comment whose payload is JSON::
#:
#:     <!-- final_review_risk_coverage:
#:          {"sourceCommitId":"…","coveredCommitId":"…","kind":"reviewed"} -->
#:
#: The two literals live here, in the ONE parser, so a consumer never restates the
#: field set. This is a stated departure from the registry-data rule: the marker's
#: NAME and its field names are owned by this parser because the parser must decide
#: which of several markers is a claim, and `coderabbit.md` names this function as
#: the one reader of those fields rather than duplicating them.
_REVIEW_COVERAGE_MARKER = 'final_review_risk_coverage'
_REVIEW_COVERAGE_REVIEWED_KIND = 'reviewed'
#: A commit ID as a coverage marker may carry it: all hex, any length. The field is
#: dedicated to the commit a review covered, so a hex value there IS a commit however
#: abbreviated; a word that is not hex (``pending``, ``n/a``) names no commit at all.
_HEX_TOKEN = re.compile(r'[0-9a-f]+')
#: The fields the marker's JSON payload carries. One list, consumed by the parser
#: below and by the runbook-lane guard, so neither restates a private vocabulary.
REVIEW_COVERAGE_FIELDS = ('sourceCommitId', 'coveredCommitId', 'kind')
#: The HTML-comment OPENER the marker appears in. Presence is tested against this
#: literal at the START of a line, not against the bare identifier: a review body may
#: MENTION the marker name in prose, quote the marker in a blockquote or a fenced
#: example, or wrap it in inline code — none of those is the bot's own claim.
_REVIEW_COVERAGE_OPENING = '<!-- ' + _REVIEW_COVERAGE_MARKER + ':'


def _balanced_json_object(text: str) -> str | None:
    """Return the first balanced ``{...}`` object in ``text``, or ``None``.

    A non-greedy ``\\{.*?\\}`` stops at the FIRST ``}``, so a nested payload is read
    as unparseable. This scans by brace depth and honours JSON strings, so a nested
    object or a brace inside a string is part of the same payload.
    """
    start = text.find('{')
    if start < 0:
        return None
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        character = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif character == '\\':
                escaped = True
            elif character == '"':
                in_string = False
            continue
        if character == '"':
            in_string = True
        elif character == '{':
            depth += 1
        elif character == '}':
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


#: How many lines after the opener a multi-line JSON payload may span before the
#: marker is read as present-but-unreadable. The bot's own summary wraps its payload
#: over two lines; the bound only stops a malformed body from scanning the comment.
_COVERAGE_PAYLOAD_MAX_LINES = 40


def _coverage_opener_position(line: str) -> int:
    """The position of a coverage-marker opener at the START of ``line``, or ``-1``.

    A line whose prefix before the opener is anything but spaces — a blockquote
    marker (``>``), inline code (a backtick) — is a QUOTE of the marker, not the
    bot's claim, and is read as no marker at all. That is what lets the provider's
    own ``commit_id`` stand when a review body merely quotes a marker.
    """
    position = line.find(_REVIEW_COVERAGE_OPENING)
    if position < 0:
        return -1
    prefix = line[:position]
    if prefix.strip() or len(prefix) > 3 or '\t' in prefix:
        return -1
    return position


def _coverage_payload_at(lines: list[str], index: int) -> tuple[bool, dict | None] | None:
    """``(present, fields)`` for a marker starting on ``lines[index]``, or ``None``.

    ``None`` is "this line does not open a marker". ``(True, None)`` is a marker
    whose payload could not be read — a claim nobody can evaluate. The payload may
    span several lines (the bot's summary shows a two-line marker), so the JSON is
    looked for across the following lines when the opener's own line does not close
    it.
    """
    line = lines[index]
    position = _coverage_opener_position(line)
    if position < 0:
        return None
    first = line[position + len(_REVIEW_COVERAGE_OPENING) :]
    payload = _balanced_json_object(first)
    if payload is None and '-->' not in first:
        joined = first
        for extra in lines[index + 1 : index + 1 + _COVERAGE_PAYLOAD_MAX_LINES]:
            # A fence line ends the marker's own text: a payload-shaped object in a
            # later fenced example is NOT this marker's payload.
            if _fence_marker(extra) is not None:
                break
            joined += '\n' + extra
            payload = _balanced_json_object(joined)
            if payload is not None:
                break
            if '-->' in extra:
                break
    if payload is None:
        return True, None
    try:
        fields = json.loads(payload)
    except (TypeError, ValueError):
        return True, None
    return True, fields if isinstance(fields, dict) else None


def _coverage_payload(body: str) -> tuple[bool, dict | None]:
    """Return ``(present, fields)`` for a review-coverage marker in ``body``.

    ``present`` says a marker occurs outside a CLOSED fenced code block — tested on
    the opener at the start of a line, not on the bare identifier, so a review body
    that merely mentions the name, quotes the marker, or shows it in a fenced
    example is not a claim. ``fields`` is its parsed JSON object (which may span
    several lines), or ``None`` when the payload is absent or unreadable. The pair
    keeps "no marker" and "marker that cannot be read" distinguishable, which is
    exactly the distinction a fail-closed consumer needs: the first is no claim, the
    second is a claim nobody can evaluate — and the second must never fall through
    to an arm that would credit.

    A marker after an UNTERMINATED fence is the second state, not the first: the
    fence never closes, so the parser cannot know whether the marker is quoted or is
    the bot's claim. Reporting it as present-but-unreadable keeps the decision
    fail-closed instead of falling through to the token arm. A marker inside a fence
    that DOES close is a quote and remains no marker.
    """
    text = body or ''
    lines = text.splitlines()
    fence: tuple[str, int] | None = None
    unclosed_marker_seen = False
    for index, line in enumerate(lines):
        marker = _fence_marker(line)
        if fence is not None:
            if marker is not None and marker[0] == fence[0] and marker[1] >= fence[1] and not marker[2].strip():
                fence = None
                # A marker seen inside THIS fence was a quote: the fence closed, so
                # it must not license the unclosed-fence state for a LATER, unrelated
                # fence that happens to stay open.
                unclosed_marker_seen = False
            elif _coverage_opener_position(line) >= 0:
                unclosed_marker_seen = True
            continue
        if marker is not None:
            fence = (marker[0], marker[1])
            continue
        found = _coverage_payload_at(lines, index)
        if found is not None and found[0]:
            return True, found[1]
    if fence is not None and unclosed_marker_seen:
        return True, None
    return False, None


def review_coverage_marker_present(body: str) -> bool:
    """Whether ``body`` carries a review-coverage marker at all, readable or not."""
    return _coverage_payload(body)[0]


def review_coverage_is_finished(body: str) -> bool:
    """Whether ``body``'s coverage marker is a READABLE, FINISHED review artifact.

    A coverage marker is an artifact SHAPE: a summary in its in-progress state, or one
    whose payload cannot be parsed, carries the same literal without being a finished
    review. Consumers deciding whether a comment may be an ANSWER use this predicate,
    so such a comment is skipped exactly as a marker-less one is — never admitted and
    then reported as a decline the bot never made.
    """
    present, fields = _coverage_payload(body)
    if not present or fields is None:
        return False
    return str(fields.get('kind') or '').strip().lower() == _REVIEW_COVERAGE_REVIEWED_KIND


def review_coverage_names_commit(body: str) -> bool:
    """Whether ``body``'s coverage marker is a READABLE, FINISHED review naming a commit.

    The head-free companion to :func:`review_coverage_verdict`, for the one question a
    consumer can ask before any head is known: does this comment claim a finished
    review of some commit? ``kind: reviewed`` alone is not enough — an unreadable
    payload, a non-``reviewed`` kind and a marker naming no covered commit are all
    claims nobody can evaluate, and PLAN-LB-132 established that such an edit credits
    nothing. The retired ``<!-- recent_review_start -->`` wrapper names no commit and
    therefore answers ``False`` here as well; it remains admissible participation
    EVIDENCE under the registry, which is a different question.

    The value must be a COMMIT ID — an all-hex token (:data:`_HEX_TOKEN`). A dedicated
    field names a commit, so any hex value in it is one however abbreviated; a
    placeholder (``pending``, ``n/a``, ``unknown``) is not, and a marker carrying one
    is a claim nobody can place. A refusal body beside
    ``{"kind": "reviewed", "coveredCommitId": "pending"}`` therefore carries no
    exemption from the refusal exclusion at any of the three finished-review sites.
    """
    present, fields = _coverage_payload(body)
    if not present or fields is None:
        return False
    if str(fields.get('kind') or '').strip().lower() != _REVIEW_COVERAGE_REVIEWED_KIND:
        return False
    covered = str(fields.get('coveredCommitId') or '').strip() or str(fields.get('sourceCommitId') or '').strip()
    return bool(_HEX_TOKEN.fullmatch(covered.lower()))


def _is_participation_evidence(comment: dict, bot_kind: str) -> bool:
    """True if ``comment`` is ADMISSIBLE participation evidence for ``bot_kind``.

    Two registry reads, both generic — no bot name appears here:

    1. SHAPE — the comment's ``kind`` is one of the publish shapes the bot declares
       in ``participation_evidence``.
    2. CONTENT — when the bot declares ``participation_evidence_markers`` entries for
       THAT shape, the body carries at least one of the declared literals. A shape a
       bot publishes both before its review completes and after it finishes credits
       only the artifact carrying a finished-review literal, so a pre-review
       walkthrough in a declared shape is not evidence. An undeclared shape is
       FAIL-OPEN and credits on the shape alone (see
       ``bot_registry.participation_evidence_markers_for``).

    This is the admissibility question only. The refusal exclusion and the
    ``participation_requires_update`` currency test stay at the call site, because
    they answer different questions: a refusal is admissible-shaped but is evidence
    of NON-participation, and the currency test decides WHICH commit an admissible
    comment reviewed. A comment this predicate rejects is therefore neither
    credited nor stale — it is not a review artifact at all.
    """
    kind = comment.get('kind') or 'inline'
    if kind not in bot_registry.participation_evidence(bot_kind):
        return False
    markers = bot_registry.participation_evidence_markers_for(bot_kind, kind)
    if not markers:
        return True
    body = str(comment.get('body') or '')
    return any(marker in body for marker in markers)


def is_finished_review(comment: dict, bot_kind: str) -> bool:
    """Whether ``comment`` is a FINISHED review by ``bot_kind`` — the ONE reader.

    The done rule rests on one question — is a finished review on record — and this
    is its only answer. The producer builds ``github_pr`` ``finished_review_bots[]``
    with it, the post chokepoint (``github_re_review._qualifying_review_on_record``)
    and the runbook lane's ``review-gate --required-reviewer`` check ask it too, so
    the three sites cannot answer a formal review differently.

    A comment is a finished review only when ALL of these hold:

    - it is not a refusal notice that carries no readable finished marker NAMING A
      COMMIT. A refusal submitted as a review object proves the bot did NOT review;
      the one exception is a body that is a refusal AND carries a readable finished
      marker that names the commit it covered, which CodeRabbit publishes when its
      summary keeps a later limit notice beside its verdict
      (:func:`review_coverage_names_commit`). A ``kind: reviewed`` marker that names
      no commit claims a review nobody can place, so it is not a finished review and
      does not exempt the refusal that carries it. The refusal test
      is :func:`_is_refusal_notice` — the producer's own — never the enumerative arm,
      which runs at a different pipeline position and answers a different question.
    - it is admissible participation evidence for the bot (:func:`_is_participation_evidence`):
      the comment's kind is one of the bot's declared publish shapes, and carries
      that shape's declared content marker where one is declared.
    - a ``review_body`` names the commit it reviewed, in the provider's
      ``commit_id`` or in a readable finished coverage marker that names one. An
      empty commit names no head, so it is no finished review.
    - an ``issue_comment`` carries a readable finished coverage marker that names a
      covered commit (:func:`review_coverage_names_commit`).

    Any other kind — an inline comment on its own, a walkthrough in an undeclared
    shape — is not a finished review. An inline comment is a line comment BY a
    review, and the review it belongs to carries the artifact this reads.
    """
    body = str(comment.get('body') or '')
    if _is_refusal_notice(body, bot_kind) and not review_coverage_names_commit(body):
        return False
    if not _is_participation_evidence(comment, bot_kind):
        return False
    kind = comment.get('kind') or 'inline'
    if kind == 'review_body':
        return bool(str(comment.get('commit_id') or '').strip()) or review_coverage_names_commit(body)
    if kind == 'issue_comment':
        return review_coverage_names_commit(body)
    return False


def review_coverage_verdict(body: str, head_sha: str) -> bool | None:
    """Return what a review-coverage marker says about ``head_sha``, or no verdict.

    The marker a bot publishes on its finished summary names the commit the review
    COVERED, so it is head-bound evidence in the comment's own text. Three answers,
    because the marker has three states:

    - ``True`` — the marker names ``head_sha`` as the covered commit and its
      ``kind`` is ``reviewed``. The review covers the merge candidate.
    - ``False`` — the marker is present but is not a finished review of ``head_sha``:
      its payload is unreadable, it names another commit, it carries no covered
      commit, or its ``kind`` is anything else. A present marker is a claim, so a
      false one never falls back to a ledger arm that would credit an edit.
    - ``None`` — no verdict. The body carries no marker, or ``head_sha`` could not
      be read. ``None`` is never a claim that the review is current; the caller keeps
      its own rule for the case the marker does not speak to.

    ``coveredCommitId`` decides; ``sourceCommitId`` is the fallback when the
    covered field is absent. Both are compared for EQUALITY against ``head_sha``,
    never by prefix, and case-insensitively.
    """
    if not (head_sha or '').strip():
        return None
    present, fields = _coverage_payload(body)
    if not present:
        return None
    if fields is None:
        return False
    kind = str(fields.get('kind') or '').strip().lower()
    if kind != _REVIEW_COVERAGE_REVIEWED_KIND:
        return False
    covered = str(fields.get('coveredCommitId') or '').strip() or str(fields.get('sourceCommitId') or '').strip()
    if not covered:
        return False
    return covered.lower() == head_sha.strip().lower()


def named_commit_currency(body: str, head_sha: str) -> bool | None:
    """Return what the commits ``body`` names say about a review of ``head_sha``.

    Three answers, because the question has three outcomes:

    - ``True`` — ``body`` names ``head_sha``. The comment is about the merge
      candidate.
    - ``False`` — ``body`` names at least one commit and none of them is
      ``head_sha``. The comment is about another commit, whatever its timestamps or
      edit history say.
    - ``None`` — no verdict. ``body`` names no commit, or ``head_sha`` could not be
      read. The caller keeps its own rule for that case; ``None`` is never a claim
      that the review is current.

    A body naming several commits is current when ANY of them is ``head_sha``: a
    review that lists a base and a head, or quotes another commit beside the one it
    reviewed, is still a review of the merge candidate.

    A body carrying a review-coverage marker is decided by THAT marker first
    (:func:`review_coverage_verdict`): the marker is the bot's own structured claim
    about which commit it covered, and its ``kind`` also says whether the review
    finished. A marker that cannot be parsed yields ``False`` — an unreadable claim
    never falls back to the token arm.
    """
    if not (head_sha or '').strip():
        return None
    coverage = review_coverage_verdict(body, head_sha)
    if coverage is not None:
        return coverage
    if not named_commits(body):
        return None
    return bot_claimed_sha_matches_head(body, head_sha)


# ---------------------------------------------------------------------------
# The enumerative arm — recognising a refusal no earlier arm matched
# ---------------------------------------------------------------------------

#: Upper bound (in characters, exclusive) on the body length below which
#: an anchor-less comment from a registered bot is read as an unrecognised refusal.
#:
#: ``None`` means NO THRESHOLD WAS DERIVED, and it is the shipped value. The bound
#: is defined to be the shortest GENUINE review comment actually observed in the
#: finding corpus; the measurement that would derive it enumerated a corpus of 1
#: plan holding 0 ``pr-comment`` findings, so no genuine review comment was
#: observed and no bound is derivable from evidence.
#:
#: A guessed value is deliberately NOT substituted. This arm errs in the blocking
#: direction — a genuine short review it mistakes for a refusal withholds real
#: feedback and blocks a merge — so an unmeasured bound would trade a silent
#: failure for a loud one on no evidence. With ``None`` the arm never fires, so it
#: cannot change a verdict — the non-firing branch by construction rather than by
#: falling through an ``else``.
#:
#: Populate it from a real measurement over a non-empty corpus, never by estimate.
UNRECOGNISED_REFUSAL_MAX_CHARS: int | None = None

#: Markers whose presence proves a body carries a CODE REFERENCE, and therefore
#: that it is review feedback rather than a status notice. Any one of them vetoes
#: the enumerative arm.
_CODE_ANCHOR_MARKERS: tuple[re.Pattern[str], ...] = (
    # Fenced code block (``` or ~~~), the carrier of a suggested patch.
    re.compile(r'```|~~~'),
    # Inline code span — a single backtick pair around at least one character.
    re.compile(r'`[^`]+`'),
    # Diff hunk header, e.g. ``@@ -12,7 +12,9 @@``.
    re.compile(r'@@[^@]*@@'),
    # ``path/to/file.ext:123`` — a file:line anchor pointing into the diff.
    re.compile(r'\b[\w./-]+\.[A-Za-z0-9]{1,10}:\d+\b'),
    # A ``<details>`` disclosure block — the structural carrier of a finding.
    re.compile(r'<details', re.IGNORECASE),
)


def _has_code_anchor(body: str) -> bool:
    """Return True when ``body`` carries any code-reference anchor.

    A body pointing at code is review feedback, whatever its length. This is the
    veto that keeps a short-but-genuine review out of the enumerative arm.
    """
    return any(marker.search(body) for marker in _CODE_ANCHOR_MARKERS)


def _is_unrecognised_refusal(body: str, bot_kind: str | None = None) -> bool:
    """Return True when ``body`` is a refusal NO earlier recognition arm matched.

    The enumerative arm of the refusal-recognition stack, and the one that closes
    the gap where a reworded refusal is filed as ordinary review feedback while its
    author is credited as a participant. It is called by BOTH refusal consumers —
    ``github_pr.cmd_fetch_findings``'s pre-filter chain and
    ``github_re_review._ReReviewStrategy._refusal_record`` — from this one
    definition; there is no second implementation.

    It fires only when EVERY one of the following holds:

    - ``bot_kind`` resolves to a REGISTERED bot. A human's short comment is never
      an unrecognised refusal.
    - :func:`_is_refusal_notice` already declined, i.e. neither the registry arm nor
      the structural arm recognised the body. This arm never overrides an arm that
      DID read the notice.
    - the body carries no marker from that bot's own ``ignore_patterns`` — its
      declared clean-review text is never a refusal.
    - the body carries no code-reference anchor at all (:func:`_has_code_anchor`).
    - the body is shorter than
      :data:`UNRECOGNISED_REFUSAL_MAX_CHARS`.

    **Position in the pipeline is load-bearing.** This arm MUST be consulted AFTER
    the acting bot's ``ignore_patterns`` noise filter has run. A bot's own declared
    clean-review text (CodeRabbit's ``No actionable comments were generated``) is
    short, anchor-less, and authored by a registered bot — it satisfies every
    condition above, and only the noise filter having already removed it keeps this
    arm from reading it as a refusal.

    **Every fallible input has its own named NON-firing branch**, rather than one
    ``else`` covering all of them. A predicate assembled from fallible reads has
    more outcomes than it has truth values, and folding the missing-input outcome
    into the ``False`` branch would assert "this is not a refusal" on evidence
    nobody gathered. The absent-threshold branch is the one that matters most: with
    no measured bound the arm returns ``False`` for every input, so it is inert and
    no verdict moves.
    """
    # Non-firing branch 1 — no derived threshold. Deliberately FIRST: with no
    # measured bound there is no admissible way to fire, whatever the other inputs
    # say, and this is the branch that keeps the tightening off an unmeasured
    # corpus.
    threshold = UNRECOGNISED_REFUSAL_MAX_CHARS
    if threshold is None:
        return False

    # Non-firing branch 2 — no body to classify.
    if not body:
        return False

    # Non-firing branch 3 — unresolvable or unregistered author. Normalised on both
    # sides, matching how every other registry-sourced membership test compares.
    if not bot_kind:
        return False
    normalized = bot_kind.strip().lower()
    if normalized not in {kind.strip().lower() for kind in bot_registry.bot_kinds()}:
        return False

    # Non-firing branch 4 — an earlier arm already recognised this body. This arm
    # reports only what the others could not read.
    if _is_refusal_notice(body, bot_kind):
        return False

    # Non-firing branch 5 — the acting bot's OWN declared clean-review text. The
    # call-site ordering (this arm runs after the noise filter) already keeps such
    # a body away from here, but asserting it locally makes the guarantee a
    # property of the PREDICATE rather than of every caller's stage order — so a
    # future consumer that calls this arm too early still cannot read a bot's
    # clean review as a refusal. Defence in depth, not a replacement for the
    # ordering: see this module's docstring for why the ordering is what the
    # design rests on.
    if any(marker in body for marker in bot_registry.ignore_patterns(bot_kind)):
        return False

    # Non-firing branch 6 — the body points at code, so it is review feedback.
    if _has_code_anchor(body):
        return False

    # Non-firing branch 7 — the body is long enough to be a genuine review.
    return len(body.strip()) < threshold


# The orthogonal CAUSE axis for a detected refusal — distinct from ``rate_limit_class``
# (the awaitability axis). A refusal is caused by a diff-SIZE ceiling (remedy: a
# smaller diff) or by a rate/budget QUOTA (remedy: backoff / retry).
REFUSAL_CAUSE_SIZE = 'size'
REFUSAL_CAUSE_QUOTA = 'quota'


def refusal_cause(body: str, bot_kind: str | None = None) -> str:
    """Classify a detected refusal's CAUSE — ``'size'`` or ``'quota'``.

    The orthogonal companion to ``rate_limit_class`` (awaitability): whether the bot
    declined because the DIFF is too big (``size``) or because a rate/budget limit was
    hit (``quota``). The two axes are independent — a size refusal and a quota refusal
    can share the same ``hard_quota`` awaitability (both of Sourcery's do) — which is
    why the cause cannot be read off ``rate_limit_class`` and needs its own registry
    overlay, ``refusal_size_patterns``.

    ``size`` iff ``body`` matches one of the bot's declared ``refusal_size_patterns``;
    every other refusal is ``quota``, the rate/budget default. This assumes ``body`` is
    ALREADY a refusal — the caller gates on :func:`_is_refusal_notice` — so it does not
    re-detect. A structurally-detected refusal from an unregistered bot declares no
    size pattern and so classifies ``quota``, which is correct: the rate-limit shape the
    structural recogniser matches ("exceeded / reached / hit your limit") is a quota
    shape, while a size ceiling ("larger than the review limit of") is invisible to it
    and reaches recognition only through a declared pattern.

    The literal test folds CASE, exactly as the registry arm that recognised the body
    does: a notice the stack read as a refusal keeps its own cause whatever case it was
    written in, so recognition and classification cannot disagree about one body.
    """
    folded = body.casefold()
    if bot_kind and any(marker.casefold() in folded for marker in bot_registry.refusal_size_patterns(bot_kind)):
        return REFUSAL_CAUSE_SIZE
    return REFUSAL_CAUSE_QUOTA


# The refusal SCOPE axis — which LIMIT a quota refusal names. Orthogonal to both the
# cause (`size` vs `quota`) and the awaitability class, and it decides exactly one
# remedy: whether closing and re-opening the pull request can reset the limit.
# ``per_pr`` is the default because nothing observed says otherwise; ``account`` is
# declared per refusal by the bot's registry overlay.
REFUSAL_QUOTA_SCOPE_ACCOUNT = 'account'
REFUSAL_QUOTA_SCOPE_PER_PR = 'per_pr'
REFUSAL_QUOTA_SCOPES = (REFUSAL_QUOTA_SCOPE_ACCOUNT, REFUSAL_QUOTA_SCOPE_PER_PR)


def refusal_quota_scope(body: str, bot_kind: str | None = None) -> str:
    """Classify which limit a refusal names — ``'account'`` or ``'per_pr'``.

    The third axis of a refusal, beside its cause (:func:`refusal_cause`) and the
    bot's awaitability class. A refusal is ``account`` when ``body`` matches one of
    the bot's declared ``refusal_quota_scope_patterns``; every other refusal is
    ``per_pr``, the reading that nothing observed says the limit outlives the pull
    request.

    The distinction is load-bearing only for one recovery: close-and-reopen gives
    the bot a new PR identity, which resets a limit counted per PR and resets
    nothing on a limit counted against the account. A per-PR default therefore keeps
    that recovery exactly where it was, while a declared account-scoped notice
    routes to the operator instead of spending a PR number on a move that cannot
    help.

    Assumes ``body`` is ALREADY a refusal, exactly as :func:`refusal_cause` does: the
    caller gates on :func:`_is_refusal_notice`, so this does not re-detect. The
    literal test folds case, so recognition and classification cannot disagree about
    one body.
    """
    folded = body.casefold()
    if bot_kind and any(marker.casefold() in folded for marker in bot_registry.refusal_quota_scope_patterns(bot_kind)):
        return REFUSAL_QUOTA_SCOPE_ACCOUNT
    return REFUSAL_QUOTA_SCOPE_PER_PR


# The refusal CONDITION — what state of the world the bot's reply reports. It is read
# BEFORE the cause and the awaitability class, because one of its values says the reply
# is not a limit at all.
#
# ``rate_limited`` is the default: the bot could not review because a limit was hit, and
# the cause and class axes say which limit and whether waiting moves it.
# ``no_unreviewed_commit`` says the bot has already reviewed every commit on the PR, so
# there is nothing new for it to review. No window is open and nothing reopens by
# waiting; a caller that waits on such a record waits for nothing.
REFUSAL_CONDITION_RATE_LIMITED = 'rate_limited'
REFUSAL_CONDITION_NO_UNREVIEWED_COMMIT = 'no_unreviewed_commit'

#: The declared condition vocabulary. Consumers that validate or iterate a condition
#: value derive their population from this tuple rather than restating the members.
REFUSAL_CONDITIONS = (
    REFUSAL_CONDITION_RATE_LIMITED,
    REFUSAL_CONDITION_NO_UNREVIEWED_COMMIT,
)


def refusal_condition(body: str, bot_kind: str | None = None) -> str:
    """Classify a detected refusal's CONDITION — ``rate_limited`` or ``no_unreviewed_commit``.

    ``no_unreviewed_commit`` iff ``body`` matches one of the bot's declared
    ``no_unreviewed_commit_patterns``; every other refusal is ``rate_limited``. Like
    :func:`refusal_cause`, this assumes ``body`` is ALREADY a refusal — the caller
    gates on the recognition stack — so it names the condition rather than
    re-detecting anything. The patterns are a subset of the bot's
    ``refusal_patterns`` (enforced by the registry accessor), so a body can carry the
    ``no_unreviewed_commit`` condition only when the registry arm recognised it.

    An unregistered bot, and a bot declaring no such pattern, yield ``rate_limited``:
    the condition that says nothing new is left to review is asserted only on a
    literal the bot's own record declares. The literal test folds CASE, as the
    registry arm does — a refusal recognised in any case keeps the condition its own
    text states, so a reply that reports "nothing new to review" is never routed to a
    wait for a window it does not open.
    """
    folded = body.casefold()
    if bot_kind and any(marker.casefold() in folded for marker in bot_registry.no_unreviewed_commit_patterns(bot_kind)):
        return REFUSAL_CONDITION_NO_UNREVIEWED_COMMIT
    return REFUSAL_CONDITION_RATE_LIMITED


def refusal_size_cap(body: str, bot_kind: str | None = None) -> str:
    """Return the diff-size CAP ``body`` states, or ``''`` when it states none.

    The structural counterpart of :func:`_extract_rate_limit_eta`, and deliberately
    its mirror image: an awaitable refusal states WHEN its window reopens, a
    structural one states HOW BIG the diff was allowed to be. Both figures are read
    off the notice through per-bot registry regexes rather than encoded here, so no
    bot-name literal and no budget figure appears in this path.

    The cap is what makes a recorded coverage gap AUDITABLE — it can be reconciled
    against the diff that was actually refused — rather than merely asserted. That is
    why it is extracted from the bot's own notice at the moment of refusal instead of
    being declared as a constant: a declared figure goes stale silently when the
    provider changes its budget, and nothing would detect the drift.

    Returns ``''`` for a bot that declares no cap pattern, for a notice that states
    no figure, and for a body that is not a size refusal at all. The caller reports
    an empty cap as UNKNOWN and never substitutes a default — a cap nobody observed
    would make the gap look audited when it was not. A malformed registry pattern is
    skipped rather than raised, matching the ETA extractor: a bad registry edit must
    not break the producer's return path.
    """
    if not body or not bot_kind:
        return ''
    for pattern in bot_registry.refusal_size_cap_patterns(bot_kind):
        try:
            match = re.search(pattern, body, re.IGNORECASE)
        except re.error:
            continue
        if match is None:
            continue
        # A pattern that declares a group means "the cap is THAT group"; one that
        # declares none means "the cap is the whole match". Honour the declaration
        # rather than silently substituting one for the other.
        #
        # ``match.groups()`` is TRUTHY for a one-tuple holding ``None`` — a pattern whose
        # first group sits in a branch that did not participate (``limit of (?:[0-9]+)|(x)``)
        # matches, reports groups, and yields ``None``. Taking ``.strip()`` on that raised
        # an AttributeError out of the producer's whole return path, which is exactly the
        # failure the docstring above promises cannot happen: the ``re.error`` guard covers
        # a pattern that will not COMPILE, not one that compiles and captures nothing.
        #
        # A declared group that captured nothing yields NO figure and moves to the next
        # pattern — never a fallback to ``group(0)``. That fallback is the wrong kind of
        # graceful: on ``review limit of ([0-9]*)`` against a notice stating no number it
        # returns the prose ``"review limit of"``, which is comma-free, survives the CLI,
        # and renders as ``cap: review limit of`` beside a real measurement — making the
        # gap look audited against a figure nobody observed, the precise thing the
        # unknown-cap discipline forbids. Unknown is the honest answer.
        if match.groups():
            captured = (match.group(1) or '').strip()
            if not captured:
                continue
        else:
            captured = match.group(0).strip()
            if not captured:
                continue
        # Commas are stripped because the cap crosses a COMMA-SEPARATED CLI boundary
        # (``--refusal-size-caps "bot:cap"``), where a thousands separator would split
        # one record into two malformed ones. Removing it also leaves a figure that
        # compares directly against a measured diff size, which is the whole point of
        # recording it.
        return captured.replace(',', '')
    return ''


def measure_diff_size(pr_number: int) -> str:
    """Return this PR's measured diff size as ``"{n} changed lines"``, or ``''``.

    The second half of an auditable coverage gap. A recorded cap says what the
    reviewer's ceiling was; without the size of the diff that hit it, a reader can
    only take the refusal's word for it. Recording both makes the gap checkable:
    the operator accepting it can see how far over the line the PR actually was.

    **The unit is stated in the value, and it is deliberately NOT the reviewer's
    unit.** A provider's ceiling is expressed in whatever it counts — Sourcery's is
    diff CHARACTERS — and counting those exactly means downloading the whole patch,
    which is most expensive precisely on the oversized PRs where this fires. Changed
    lines come from the PR's existing metadata for one cheap call. So the two figures
    are an ORDER-OF-MAGNITUDE comparison, not an equality check, and carrying the unit
    inside the string is what stops a reader treating "150000 diff characters" against
    "1240 changed lines" as an exact reconciliation.

    Returns ``''`` when the read fails, is unparseable, or reports no numbers —
    UNKNOWN, never a zero. A zero would read as "an empty diff was refused for being
    too big", which is a claim this function has no evidence for.
    """
    returncode, stdout, _stderr = github_ops.run_gh(['pr', 'view', str(pr_number), '--json', 'additions,deletions'])
    if returncode != 0 or not stdout.strip():
        return ''
    try:
        payload = json.loads(stdout)
    except (ValueError, TypeError):
        return ''
    if not isinstance(payload, dict):
        return ''
    additions = payload.get('additions')
    deletions = payload.get('deletions')
    if not isinstance(additions, int) or not isinstance(deletions, int):
        return ''
    return f'{additions + deletions} changed lines'


def _extract_rate_limit_eta(body: str, bot_kind: str) -> str:
    """Return the reset ETA ``bot_kind`` stated in ``body``, or ``''`` when none.

    The ETA phrasings are registry data — each bot's ``rate_limit_eta_patterns``
    in its ``automatic-review/standards/{bot_kind}.md`` block — so no bot-name
    literal and no per-bot branch appears here. The first pattern that yields a
    figure wins; its first capturing group is the ETA when the pattern declares
    one, otherwise the whole match is used. A bot that declares no ETA patterns
    (or whose notice states no ETA) yields ``''`` — the caller treats an absent
    ETA as "unknown when the window reopens", never as "reopens now".

    A malformed pattern in the data layer is skipped rather than raised: a bad
    registry edit must not break the poll return path.

    A declared group that captured NOTHING is resolved exactly as
    :func:`refusal_size_cap` resolves it, and for the same reason.
    ``match.groups()`` is TRUTHY for a one-tuple holding ``None`` — a pattern whose
    first group sits in a branch that did not participate
    (``wait (?:[0-9]+ minutes)|(x)``) matches, reports groups, and yields ``None``;
    calling ``.strip()`` on that raised an AttributeError out of the poll's whole
    return path. That is precisely the failure the ``re.error`` guard does NOT
    cover: the guard catches a pattern that will not COMPILE, not one that compiles
    and captures nothing. Such a pattern yields NO figure and moves to the next
    pattern — there is deliberately no fallback from an empty group to ``group(0)``,
    which would hand back the surrounding prose as though it were an observed ETA.
    """
    for pattern in bot_registry.rate_limit_eta_patterns(bot_kind):
        try:
            match = re.search(pattern, body, re.IGNORECASE)
        except re.error:
            continue
        if match is None:
            continue
        captured = (match.group(1) or '').strip() if match.groups() else match.group(0).strip()
        if not captured:
            continue
        return captured
    return ''


#: One ``<number> <unit>`` term of a stated reset time. The unit is matched on its
#: stem, so ``minute`` / ``minutes`` and the abbreviations a notice may use
#: (``min``, ``sec``, ``hr``) all read as the same unit. Days are included because
#: a budget notice states its reset days ahead ("3 days and 17 hours").
_ETA_TERM = re.compile(r'([0-9]+)\s*(days?|hours?|hrs?|minutes?|mins?|seconds?|secs?)\b', re.IGNORECASE)

#: Seconds per unit, keyed by the first letter of the matched unit word.
_ETA_UNIT_SECONDS = {'d': 86400, 'h': 3600, 'm': 60, 's': 1}


def rate_limit_eta_seconds(eta: str) -> int | None:
    """Return the stated reset time ``eta`` as whole seconds, or ``None`` when unreadable.

    The duration counterpart of :func:`_extract_rate_limit_eta`: that function reads
    the reset time off the notice as the text the bot wrote (``"38 minutes"``), this
    one converts that text into the number a caller claims a window with (``2280``).
    Doing the conversion here, once, is what keeps it out of the calling prose.

    Every ``<number> <unit>`` term in ``eta`` is summed, so the compound form
    ``"12 minutes and 30 seconds"`` reads as ``750`` and ``"3 days and 17 hours"`` as
    ``320400``.

    ``None`` — never ``0`` — is returned for an empty ``eta`` and for text carrying no
    readable term. Zero is a real duration ("the window is open now"); a caller that
    received it for a notice nobody could read would act on a reset time the bot never
    stated. The explicit statement that nothing was read is the record's
    ``eta_extracted`` field, which is derived from this return.
    """
    if not eta:
        return None
    terms = _ETA_TERM.findall(eta)
    if not terms:
        return None
    return sum(int(number) * _ETA_UNIT_SECONDS[unit[0].lower()] for number, unit in terms)


#: The timestamp format a record's ``written_at`` is published in — UTC, whole
#: seconds, the same shape the provider's own comment timestamps carry.
_WRITTEN_AT_FORMAT = '%Y-%m-%dT%H:%M:%SZ'


def _last_written(comment: dict) -> datetime | None:
    """Return the instant ``comment`` was last written, or ``None`` when unreadable.

    The later of the comment's ``updated_at`` and ``created_at``. A bot that
    rewrites a comment in place leaves ``created_at`` where it was, so only the
    later of the two says when the text now on the PR was written.

    ``None`` when neither stamp parses. The caller treats that as the oldest
    possible instant when choosing among comments and as unknown when it reports
    the instant, never as "written now".
    """
    # Deferred import, for the reason :func:`_detect_rate_limited_bots` states.
    import github_re_review

    stamps = [
        dt
        for dt in (
            github_re_review._parse_iso(str(comment.get('updated_at') or '')),
            github_re_review._parse_iso(str(comment.get('created_at') or '')),
        )
        if dt is not None
    ]
    return max(stamps) if stamps else None


def notice_is_stale(written: datetime | None, eta_seconds: int | None, now: datetime) -> bool:
    """Return True when a notice's stated window had already elapsed at ``now``.

    A notice written at ``written`` and stating a reset time of ``eta_seconds``
    says its window reopens at ``written + eta_seconds``. Once ``now`` has reached
    that instant the notice no longer describes an open window, and a caller that
    waited on it would wait out a time that is already over.

    ``True`` needs both figures: an unreadable write instant or a notice that
    stated no reset time yields ``False``. Nothing is called stale on the strength
    of a figure nobody read, so such a record is decided by the caller's own rule.
    """
    if written is None or eta_seconds is None:
        return False
    return (now - written).total_seconds() >= eta_seconds


def _detect_rate_limited_bots(comments: list[dict], now: datetime | None = None) -> list[dict]:
    """Return one record per registered bot whose most recently written comment is a refusal notice.

    A record is usually a rate-limit notice, and may instead be a reply saying
    nothing new is left to review; the record's ``condition`` field tells the two
    apart and is read before every other field.

    Generalizes the former single-bot discriminator to every registered
    ``bot_kind``: for each bot in the registry, select the comments that bot
    authored (resolving each comment's author through
    :func:`github_re_review.bot_kind_for_author`, which owns the ``[bot]``-suffix
    stripping and case-insensitive matching), pick the comment that bot wrote most
    recently — by the later of ``updated_at`` and ``created_at``
    (:func:`_last_written`) — and classify its body through the refusal-recognition
    arms that are answerable at this position. No bot-name literal appears in this
    path — the bot set, each bot's login, its refusal markers, its rate-limit class,
    and its ETA phrasings are all registry data.

    Sampling by the last write rather than by ``created_at`` is what makes a
    refusal written as an EDIT visible. A bot that rewrites its summary comment
    into a refusal leaves that comment's ``created_at`` unchanged, so while a
    newer-created comment by the same bot exists, sampling by creation time never
    reads the refusal. The same later-of-the-two rule is the one
    ``github_re_review._match_bot_comment`` and :func:`_detect_movement_bots` apply.

    ``now`` is the instant the comments were read, against which a notice's stated
    window is judged elapsed; it defaults to the current time and is a parameter so
    a caller that fetched the comments earlier, and a test, can state it.

    Classification goes through the shared :func:`refusal_layers` seam — the one
    :func:`_is_refusal_notice` is derived from — so this detector and the
    ``fetch_findings`` producer's pre-noise-filter stage recognize a refusal
    identically, from one place, while this detector can still report WHICH arm
    fired. See :func:`_is_refusal_notice` for why no single arm
    suffices on its own, and this module's docstring for the arms the stack
    currently defines — including the enumerative arm, which sits after the noise
    filter and so is deliberately outside this seam.

    Each detected bot yields ``{bot_kind, rate_limit_class, condition, eta,
    eta_seconds, eta_extracted, written_at, stale, cause, quota_scope, cap, layer, body}``:

    - ``condition`` is what the reply reports (:func:`refusal_condition`):
      ``rate_limited`` for a limit that was hit, ``no_unreviewed_commit`` for a
      reply saying every commit is already reviewed. It is read FIRST. A
      ``no_unreviewed_commit`` record is not a limit and is never waited for,
      whatever ``rate_limit_class`` says — that field is declared per bot and is
      emitted on every record so the shape does not vary by condition.
    - ``rate_limit_class`` distinguishes a window the caller can usefully await
      from a quota it cannot; it is registry data and fails closed to ``unknown``
      for a bot that declares none.
    - ``eta`` is the reset time the notice itself stated, or ``''`` when the
      notice stated none.
    - ``eta_seconds`` is that reset time as whole seconds
      (:func:`rate_limit_eta_seconds`), or ``None`` when none could be read. It is
      the figure a caller claims the rate window with.
    - ``eta_extracted`` is ``True`` exactly when ``eta_seconds`` is a number. Its
      ``False`` is the explicit statement that a recognised refusal yielded no
      reset time — a field of its own, so a consumer never has to infer that from
      an empty ``eta`` or an absent number.
    - ``written_at`` is the instant the notice was last written — the later of the
      comment's ``updated_at`` and ``created_at`` — as a UTC timestamp, or ``''``
      when neither stamp could be read.
    - ``stale`` is ``True`` when the window the notice stated had already elapsed
      when it was read: ``written_at`` plus ``eta_seconds`` is not after ``now``
      (:func:`notice_is_stale`). A stale record is not waited for and no window is
      claimed on it. ``False`` whenever either figure is missing, so a notice that
      stated no reset time is never called stale.
    - ``cause`` is the orthogonal SIZE-vs-QUOTA axis (:func:`refusal_cause`). A
      refusal caused by a per-PR diff ceiling is answered by a smaller diff, one
      caused by a rate/budget quota by backoff. The axes are INDEPENDENT — a size
      refusal and a quota refusal can share one ``rate_limit_class``, as both of
      Sourcery's do — so a consumer cannot derive the cause from the class, and
      carrying it explicitly is what stops the recovery path offering a wait for a
      ceiling that waiting does not move.
    - ``quota_scope`` is the LIMIT-SCOPE axis (:func:`refusal_quota_scope`):
      ``account`` when the notice names a limit counted against the account,
      ``per_pr`` otherwise. It is emitted on every record, whatever the cause, so
      the shape does not vary; it only changes a verdict where close-and-reopen
      would otherwise be chosen.
    - ``cap`` is the ceiling the size notice itself stated
      (:func:`refusal_size_cap`), or ``''`` when it stated none. An empty cap is
      reported as UNKNOWN and never defaulted: a figure nobody observed would make
      the recorded coverage gap look audited when it was not.
    - ``layer`` is the recognition arm that read the notice — the first member of
      :func:`refusal_layers` in consult order, so a registry-declared refusal
      reports ``registry_refusal_patterns`` even when the structural arm also
      fired, exactly as ``github_re_review._refusal_record`` resolves it.
    - ``body`` is the notice itself as a whitespace-collapsed, truncated excerpt
      (``github_re_review._body_excerpt``), the same excerpt ``refusals[]`` carries.

    ``layer`` and ``body`` are what this record shares with ``github_re_review``'s
    ``refusals[]`` record, so a consumer that arms a wait on either producer's
    refusal can state which arm read the notice and what the notice said, instead
    of re-deriving it after the fact. ``written_at`` and ``stale`` are this
    detector's alone; a ``refusals[]`` record does not carry them.

    ``cause`` and ``cap`` are emitted for EVERY detected refusal rather than only a
    size one, so every consumer reads ONE record shape whatever the cause; on a
    quota refusal ``cause`` is ``quota`` and ``cap`` is ``''``.

    Bots that are NOT rate-limited are simply absent from the list, so an empty
    list means "no registered bot is rate-limited" — the same signal the removed
    scalar carried, without collapsing a three-bot pipeline into one boolean.
    Detection is best-effort: any absent or malformed field degrades to "not
    rate-limited" for that bot and never raises into the poll return path.
    """
    # Deferred import: ``github_re_review`` imports ``_is_rate_limit_notice``
    # from this module at import time, so a module-level import here would close
    # a cycle. Resolving the login map through ``bot_kind_for_author`` and the
    # excerpt through ``_body_excerpt`` (rather than re-deriving either locally)
    # keeps one source of truth for the login -> bot_kind correspondence and for
    # the refusal excerpt both producers carry.
    import github_re_review

    read_at = now if now is not None else datetime.now(UTC)
    # A comment with no readable stamp sorts as the oldest possible, so it is
    # sampled only when the bot has no comment whose write instant could be read.
    oldest = datetime.min.replace(tzinfo=UTC)

    detected: list[dict] = []
    for bot_kind in bot_registry.bot_kinds():
        bot_comments = [
            c
            for c in comments
            if isinstance(c, dict) and github_re_review.bot_kind_for_author(c.get('author')) == bot_kind
        ]
        if not bot_comments:
            continue
        newest = max(bot_comments, key=lambda c: _last_written(c) or oldest)
        body = str(newest.get('body') or '')
        layers = refusal_layers(body, bot_kind)
        if not layers:
            continue
        eta = _extract_rate_limit_eta(body, bot_kind)
        eta_seconds = rate_limit_eta_seconds(eta)
        written = _last_written(newest)
        detected.append(
            {
                'bot_kind': bot_kind,
                'rate_limit_class': bot_registry.rate_limit_class(bot_kind),
                'condition': refusal_condition(body, bot_kind),
                'eta': eta,
                'eta_seconds': eta_seconds,
                'eta_extracted': eta_seconds is not None,
                'written_at': written.astimezone(UTC).strftime(_WRITTEN_AT_FORMAT) if written is not None else '',
                'stale': notice_is_stale(written, eta_seconds, read_at),
                'cause': refusal_cause(body, bot_kind),
                'quota_scope': refusal_quota_scope(body, bot_kind),
                'cap': refusal_size_cap(body, bot_kind),
                'layer': layers[0],
                'body': github_re_review._body_excerpt(body),
            }
        )
    return detected


def _detect_movement_bots(comments: list[dict], wait_start: datetime) -> list[dict]:
    """Return one record per registered bot that EDITED a comment after ``wait_start``.

    The movement arm of the wait-for-comments completion predicate. A bot that
    re-reviews by editing its single persistent comment in place produces no
    growth in the unresolved count, so the count arm is structurally blind to it;
    this arm keys on timestamp movement instead. Only bots whose registry record
    declares ``participation_requires_update: true`` are considered — for a bot
    that appends a new comment per review, the count arm already is the movement
    signal, and consulting this arm for it would double-count.

    A bot matches when ALL of the following hold for one of its comments — the
    FULL identity, never the author key alone:

    - the comment's author resolves through ``github_re_review.bot_kind_for_author``
      to exactly that ``bot_kind``;
    - its body is not a refusal notice (:func:`_is_refusal_notice`) — a bot
      editing its comment to say it could NOT review is the bot talking about
      itself, not a re-review. Mirrors ``github_re_review._match_bot_comment``;
    - the LATER of its ``updated_at`` and ``created_at`` is strictly after
      ``wait_start``. Taking the later of the two is what makes an EDITED
      persistent comment count: ``created_at`` stops advancing after the first
      review.

    **A match proves a re-review ARRIVED, not that the diff was reviewed well.**
    The returned records report arrival only and must never be rendered as
    evidence of review quality.

    Fail-closed per ADR-009 on every divergent input: a non-``dict`` element in
    the externally-fetched ``comments`` list is filtered rather than matched, and
    a timestamp that fails to parse yields ``None`` from ``_parse_iso`` and is
    dropped from the comparison — it is a NON-match, never a match-anything
    wildcard. A comment with no parseable timestamp at all therefore never
    matches. ``_parse_iso`` normalizes a timezone-naive stamp to UTC, so it never
    raises against the aware ``wait_start``.

    No bot-name literal appears here: the bot set, each login, and the arm
    selection are all registry data.
    """
    # Deferred import for the same reason :func:`_detect_rate_limited_bots` uses
    # one: ``github_re_review`` imports from this module at import time, so a
    # module-level import here would close the cycle.
    import github_re_review

    matched: list[dict] = []
    for bot_kind in bot_registry.bot_kinds():
        if not bot_registry.participation_requires_update(bot_kind):
            continue
        for comment in comments:
            if not isinstance(comment, dict):
                continue
            if github_re_review.bot_kind_for_author(comment.get('author')) != bot_kind:
                continue
            if _is_refusal_notice(str(comment.get('body') or ''), bot_kind):
                continue
            stamps = [
                dt
                for dt in (
                    github_re_review._parse_iso(str(comment.get('updated_at') or '')),
                    github_re_review._parse_iso(str(comment.get('created_at') or '')),
                )
                if dt is not None
            ]
            if not stamps:
                continue
            if max(stamps) > wait_start:
                matched.append({'bot_kind': bot_kind})
                break
    return matched


def _detector_answerability() -> tuple[bool, str]:
    """Return ``(detector_answerable, unanswerable_reason)`` from the REGISTRY alone.

    Distinguishes a timeout whose observable could never have moved from one
    where the bots were simply silent — a bare ``timed_out: true`` conflates the
    two (ADR-014: a working-but-empty substrate must be distinguishable from an
    inert one).

    The await is unanswerable in exactly two registry states, and
    ``unanswerable_reason`` names which one fired:

    - no bot kinds are registered at all, so no arm has a subject; or
    - every registered bot declares an empty ``participation_evidence``, the
      fail-closed never-provable state.

    The signal is independent of the OBSERVED comment set: an await that starts
    with zero comments, or whose bots stay silent, is ``detector_answerable:
    true`` — a genuine timeout, not an unanswerable one.
    """
    bot_kinds = bot_registry.bot_kinds()
    if not bot_kinds:
        return False, 'no bot kinds are registered'
    if all(not bot_registry.participation_evidence(bot_kind) for bot_kind in bot_kinds):
        return False, 'every registered bot declares an empty participation_evidence'
    return True, ''


def cmd_pr_create(args: argparse.Namespace) -> dict:
    """Handle 'pr create' subcommand.

    The PR body comes from ONE source: the plan-bound body store, keyed by
    ``--plan-id`` [+ ``--slot``] — a prepared scratch file consumed here and
    deleted on success.

    A genuinely plan-less caller passes ``--plan-id NO_PLAN``, which resolves to
    the shared plan-less directory, so the SAME store serves it. That is why
    there is no longer a second body source to choose between, and no
    mutual-exclusion contract to validate.
    """
    # Check auth
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_create', err)

    # ``plan_id`` is read defensively via getattr so a direct-Namespace caller
    # that bypasses the argparse parser (where it is required=True) falls
    # through to the structured error instead of raising AttributeError.
    plan_id = getattr(args, 'plan_id', None)
    if not plan_id:
        return make_error(
            'pr_create',
            '--plan-id is required; it keys the prepared body store. Genuinely '
            'plan-less callers pass --plan-id NO_PLAN.',
        )

    body, err_dict = read_and_consume_body(plan_id, BODY_KIND_PR_CREATE, getattr(args, 'slot', None))
    if err_dict or body is None:
        return make_error('pr_create', (err_dict or {}).get('message', 'body not prepared'))

    # Build command
    gh_args = ['pr', 'create', '--title', args.title, '--body', body]
    if args.base:
        gh_args.extend(['--base', args.base])
    if args.draft:
        gh_args.append('--draft')
    if getattr(args, 'head', None):
        gh_args.extend(['--head', args.head])
    # Optional --label passthrough (repeatable). create-pr applies
    # `--label skip-bot-review` when the required_bots/optional_bots union is
    # empty AND the operator actually answered that way. Under the two-list model
    # the producer classifies rather than admits (warn-but-ingest), so the label
    # is the only suppression signal on that path — and the bots honor it
    # asymmetrically, so it is best-effort.
    for label in getattr(args, 'label', None) or []:
        gh_args.extend(['--label', label])

    # Execute
    returncode, stdout, stderr = github_ops.run_gh(gh_args)
    if returncode != 0:
        return make_error('pr_create', 'Failed to create PR', stderr.strip())

    # Delete the consumed scratch body — success only, so a failed create leaves
    # the prepared body in place for the caller to retry.
    delete_consumed_body(plan_id, BODY_KIND_PR_CREATE, getattr(args, 'slot', None))

    # Parse the URL from output (gh pr create outputs the URL)
    pr_url = stdout.strip()

    # Get PR number from URL
    pr_number = 'unknown'
    if '/pull/' in pr_url:
        try:
            pr_number = pr_url.split('/pull/')[1].split('/')[0].split('?')[0]
        except (IndexError, ValueError):
            pass

    return {
        'status': 'success',
        'operation': 'pr_create',
        'pr_number': pr_number,
        'pr_url': pr_url,
    }


def cmd_pr_view(args: argparse.Namespace) -> dict:
    """Handle 'pr view' — read PR state by number, by branch, or for the current cwd HEAD.

    ``gh pr view`` takes a number, a URL, or a branch name in the SAME positional
    slot, so ``--pr-number`` and ``--head`` are a selector CHOICE rather than two
    code paths: whichever is supplied becomes that one positional. Supplying
    neither is the historical default (the PR for the current cwd HEAD); supplying
    both is a structured error, never a silent precedence rule.

    ``--pr-number`` is the selector a landing poll MUST use. Under a required
    platform merge queue the platform auto-deletes the head branch as the queue
    merges, so a ``--head``-keyed poll stops resolving at exactly the moment the
    terminal ``state: merged`` it waits for becomes observable. The PR number is
    stable across that deletion.

    The payload carries ``merge_commit_sha`` — the landing commit of a merged PR, or
    ``None`` when there is none (an open PR, or a provider reporting no merge commit).
    ``None`` is the EXPLICIT absent form and is never an empty string, because a
    consumer reading the SHA cannot distinguish ``''`` from a resolved value without
    re-deriving the PR's state. A read failure is not an absent SHA either: it surfaces
    as ``status: error`` from this verb, so absent-because-open and
    could-not-read stay distinguishable at the boundary. See
    ``github_ops.view_pr_data`` for the field's construction.
    """
    pr_number = getattr(args, 'pr_number', None)
    head = getattr(args, 'head', None)
    if pr_number and head:
        return make_error('pr_view', 'specify exactly one of --pr-number or --head, not both')
    return github_ops.view_pr_data(head=str(pr_number) if pr_number else head)


#: Bound applied to a ``pr list`` enumeration when the caller names none, and the
#: figure the verb's ``--limit`` flag defaults to.
#:
#: Distinct from :data:`_PR_LIST_LIMIT` below, which is the landing-state
#: correlation CEILING and refuses outright when a listing reaches it. This one is
#: an overridable default for a verb whose callers legitimately enumerate large
#: populations — reaching it is reported (``truncated: true``), not refused.
PR_LIST_DEFAULT_LIMIT = 100


def cmd_pr_list(args: argparse.Namespace) -> dict:
    """Handle 'pr list' — enumerate pull requests, reporting whether the listing is COMPLETE.

    ``gh pr list`` is page-bounded: given no ``--limit`` it returns its own default
    page and says nothing about what it left behind, so a caller reading the row
    count as a population silently mistakes a page for the whole set. This handler
    therefore always passes an explicit bound and reports THREE outcomes rather
    than two — a failed read (``status: error``), a COMPLETE enumeration
    (``truncated: false``), and a listing whose row count reached the bound
    (``truncated: true``), which is a population the probe could not enumerate and
    is reported as its own state rather than as a confident ``total``.

    ``total`` never travels alone: ``limit`` rides beside it on every success, so
    no consumer can quote a count without the evidence of what bounded it. This is
    the same fail-closed reading :func:`cmd_pr_landing_state` applies at
    :data:`_PR_LIST_LIMIT`, differing only in what it does with the verdict — a
    truncated listing here is REPORTED and the caller re-reads at a higher bound,
    while a landing-state correlation is simply wrong once incomplete and refuses.

    **Provider asymmetry.** ``--limit`` and ``truncated`` are GitHub-only: GitLab
    argparse-REJECTS the flag and reports no ``truncated`` field at all. Why the
    flag is declared on the GitHub front-end rather than on the shared parser is
    recorded at the registration site in ``github_ops.main``.
    """
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_list', err)

    # Read defensively via getattr so a direct-Namespace caller that bypasses the
    # argparse parser (where the flag carries the default) is still bounded
    # explicitly rather than falling back to gh's own invisible page size.
    limit = getattr(args, 'limit', None) or PR_LIST_DEFAULT_LIMIT

    gh_args = [
        'pr',
        'list',
        '--json',
        'number,url,title,state,headRefName,baseRefName',
        '--state',
        args.state,
        '--limit',
        str(limit),
    ]
    if args.head:
        gh_args.extend(['--head', args.head])

    returncode, stdout, stderr = github_ops.run_gh(gh_args)
    if returncode != 0:
        return make_error('pr_list', 'Failed to list PRs', stderr.strip())

    try:
        prs = json.loads(stdout)
    except json.JSONDecodeError:
        return make_error('pr_list', 'Failed to parse gh output', stdout[:100])

    pr_list = [
        {
            'number': pr.get('number', 0),
            'url': pr.get('url', ''),
            'title': pr.get('title', ''),
            'state': pr.get('state', 'unknown').lower(),
            'head_branch': pr.get('headRefName', ''),
            'base_branch': pr.get('baseRefName', ''),
        }
        for pr in prs
    ]
    return {
        'status': 'success',
        'operation': 'pr_list',
        'total': len(prs),
        'limit': limit,
        # Reaching the bound is indistinguishable from a population that happens
        # to be exactly that size, so both are reported as "could not enumerate".
        'truncated': len(prs) >= limit,
        'state_filter': args.state,
        'head_filter': args.head or '',
        'prs': pr_list,
    }


#: Upper bound on the PR listing for landing-state correlation. A single head
#: branch has at most a handful of PRs, so hitting this ceiling means the listing
#: may be truncated — which the handler treats as an unreadable (fail-closed)
#: result rather than a complete correlation.
_PR_LIST_LIMIT = 100


def _resolve_landing_branch(explicit: str | None) -> tuple[str | None, dict | None]:
    """Resolve the branch a landing-state query is about.

    Returns ``(branch, None)`` on success or ``(None, error_dict)`` on failure.
    An explicit ``--branch`` wins; otherwise the checked-out branch of the routed
    working tree is read via ``git rev-parse --abbrev-ref HEAD``. A detached HEAD
    (``rev-parse`` yields ``HEAD``) is an error, not a silent classification — a
    landing state must be about a NAMED branch.
    """
    if explicit and explicit.strip():
        return explicit.strip(), None
    rc, out, err = github_ops.run_git(['rev-parse', '--abbrev-ref', 'HEAD'])
    if rc != 0:
        return None, make_error('pr_landing_state', 'Could not resolve the current branch', err.strip())
    branch = out.strip()
    if not branch or branch == 'HEAD':
        return None, make_error(
            'pr_landing_state',
            'Refusing to classify a detached HEAD — pass --branch to name the branch explicitly',
            branch,
        )
    return branch, None


def _branch_tip_sha(branch: str) -> tuple[str | None, dict | None]:
    """Resolve ``branch``'s current tip SHA, or ``(None, error_dict)``.

    The tip SHA is what makes PR correlation revision-accurate: ``gh pr list
    --head`` returns EVERY PR ever opened from the branch NAME, including one that
    merged an earlier tip and left the name to be reused. Only a PR whose head is
    the branch's current tip speaks to the revision being classified.

    Three answers, in resolution order: the local branch ref
    (``refs/heads/{branch}``), the remote-tracking ref
    (``refs/remotes/origin/{branch}``), and the remote itself
    (``git ls-remote --heads origin {branch}``). The remote arms are what let a
    merged branch still be classified after its refs were deleted locally and on
    the remote — the state a foreign repository is left in by branch cleanup.

    ``(None, None)`` is the third answer: the branch exists in none of the three
    places. That is not a failure to read — it means no unlanded commit lives
    under the name — so the caller classifies from the PR listing alone rather
    than reporting an unreadable tip. An UNREADABLE remote (a git failure) stays
    ``(None, error_dict)``: the handler cannot tell "no such branch" from "could
    not ask", and a landing verdict must not rest on that.
    """
    for rev in (f'refs/heads/{branch}', f'refs/remotes/origin/{branch}'):
        rc, out, _err = github_ops.run_git(['rev-parse', '--verify', '--quiet', rev])
        if rc == 0:
            sha = out.strip()
            if sha:
                return sha, None
    rc, out, err = github_ops.run_git(['ls-remote', '--heads', 'origin', branch])
    if rc != 0:
        return None, make_error('pr_landing_state', f'Could not resolve the tip SHA of branch {branch!r}', err.strip())
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == f'refs/heads/{branch}':
            return parts[0], None
    return None, None


def _branch_pushed_state(rev: str) -> tuple[bool | None, dict | None]:
    """Return ``(pushed, None)`` or ``(None, error_dict)`` for ``rev``.

    ``git branch -r --contains <rev>`` lists the remote-tracking branches that
    contain the rev's tip; ``rc == 0`` with non-empty output proves the commit is
    on a remote, ``rc == 0`` with empty output proves it is not. A NON-zero exit
    is neither proof — it is an UNREADABLE result, returned as ``(None, error)``
    so the caller can fail closed rather than silently reading a git failure as
    ``unpushed``, which would clear the archive gate on evidence nobody read.

    The caller passes the resolved tip SHA, never the branch NAME: after branch
    cleanup only ``refs/remotes/origin/{branch}`` may remain, and a bare short
    name no longer rev-parses then, while the SHA always does.
    """
    rc, out, err = github_ops.run_git(['branch', '-r', '--contains', rev])
    if rc != 0:
        return None, make_error(
            'pr_landing_state',
            f'Could not determine whether the commit {rev!r} is on a remote',
            err.strip(),
        )
    return bool(out.strip()), None


def cmd_pr_landing_state(args: argparse.Namespace) -> dict:
    """Handle 'pr landing-state' — classify a branch's done-ness at the PR, not the commit.

    Automates the deterministic correlation a foreign task's done-ness requires —
    resolve the branch and its tip SHA, list the branch's PRs, keep only those
    whose head IS that tip, test remote containment, correlate — and returns
    exactly one member of :data:`ci_base.LANDING_STATES` (``merged`` / ``pr_open``
    / ``pushed_no_pr`` / ``unpushed``). The pure correlation is
    :func:`ci_base.derive_landing_state`; this handler only gathers its inputs.

    **Fails closed on unreadable evidence.** A merged/open verdict rests on the PR
    listing and a pushed/unpushed verdict on git containment; whenever the
    evidence a verdict depends on cannot be read — auth failure, a truncated
    listing, a malformed/absent PR state, an unresolvable tip, or a git
    containment failure that the verdict rests on — the handler returns
    ``status: error`` rather than a state that could clear the archive gate. Only
    a **tip-matching** PR counts, so a stale PR that merged an earlier tip on a
    reused branch name cannot report ``merged`` for new, unlanded commits.

    **A branch whose refs are gone is still readable.** The tip is resolved from
    the local ref, then from ``origin``, then from the remote directly. When the
    branch exists in none of them, nothing unlanded can live under the name, so
    the same-repository PRs in the listing alone decide: a MERGED PR reads
    ``merged`` — the state a merged change keeps after branch cleanup — an OPEN PR
    is an inconsistency error (an open PR implies an existing ref), and no MERGED
    or OPEN PR is an error naming ``branch_absent``. A cross-repository PR is
    skipped there: ``gh pr list --head`` matches the head BRANCH NAME alone, so a
    fork PR can carry the same name and says nothing about this repository.

    Routed through the CI router's ``--project-dir``, every git/gh subprocess runs
    in the named working tree, so the verb answers "did THIS repository's change
    land?" for a foreign checkout as readily as for the host one. It is the
    backing signal the pre-archive gate reads: a foreign deliverable resolving to
    ``pushed_no_pr`` is a change committed and pushed to a branch that no PR
    carries anywhere — the failure this plan closes.
    """
    branch, err_dict = _resolve_landing_branch(getattr(args, 'branch', None))
    if err_dict is not None:
        return err_dict
    assert branch is not None  # narrowed by the err_dict guard

    # PR state is authoritative, but answering it needs auth; a merged/open
    # verdict must not be silently downgraded to pushed_no_pr because gh was
    # unauthenticated, so an auth failure is a hard error here.
    is_auth, auth_err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_landing_state', auth_err)

    tip_sha, err_dict = _branch_tip_sha(branch)
    if err_dict is not None:
        return err_dict

    rc, stdout, stderr = github_ops.run_gh(
        [
            'pr',
            'list',
            '--head',
            branch,
            '--state',
            'all',
            '--limit',
            str(_PR_LIST_LIMIT),
            '--json',
            'number,state,url,headRefName,headRefOid,isCrossRepository',
        ]
    )
    if rc != 0:
        return make_error('pr_landing_state', f'Failed to list PRs for branch {branch!r}', stderr.strip())
    try:
        prs = json.loads(stdout)
    except json.JSONDecodeError:
        return make_error('pr_landing_state', 'Failed to parse gh output', stdout[:100])
    if not isinstance(prs, list):
        return make_error('pr_landing_state', 'gh pr list returned a non-list payload', str(prs)[:100])
    # Fail closed on a truncated listing: an unread PR could carry the merged/open
    # state, so a result at the ceiling is not a complete correlation.
    if len(prs) >= _PR_LIST_LIMIT:
        return make_error(
            'pr_landing_state',
            f'gh pr list returned {len(prs)} PRs at the --limit {_PR_LIST_LIMIT} ceiling for branch '
            f'{branch!r}; the listing may be truncated and cannot be reliably correlated',
        )

    # Validate every entry, then keep only PRs whose head IS the current tip.
    tip_pr_states: list[str] = []
    branch_pr_states: list[str] = []
    for pr in prs:
        if not isinstance(pr, dict):
            return make_error('pr_landing_state', 'gh pr list returned a non-object PR entry', str(pr)[:100])
        state = pr.get('state')
        if not isinstance(state, str) or not state.strip():
            return make_error('pr_landing_state', 'gh pr list returned a PR entry with no usable state', str(pr)[:100])
        # `--head` matches headRefName ALONE, so a fork PR can carry the same head
        # name. With a tip to compare against, `headRefOid` settles that; with no
        # tip (the branch exists nowhere) only a same-repository PR can speak to
        # THIS repository's branch, so a cross-repository one is skipped.
        if pr.get('isCrossRepository') is not True:
            branch_pr_states.append(state)
        if tip_sha is not None and str(pr.get('headRefOid') or '') == tip_sha:
            tip_pr_states.append(state)

    if tip_sha is None:
        # The branch exists nowhere, so no unlanded commit lives under the name and
        # there is no tip to match: the listing alone settles the state. A MERGED
        # PR means the change landed and its refs were cleaned up; an OPEN PR
        # contradicts a missing ref, so the read is inconsistent; nothing at all
        # means the branch was never pushed.
        #
        # An OPEN beside a MERGED is the reused-name edge, and the inconsistency
        # wins there: an open PR implies a live ref the read could not find, so a
        # `merged` drawn from the old PR would clear the pre-archive gate on a read
        # nobody could verify. Fail closed, and let the operator look.
        normalized = {str(state).strip().upper() for state in branch_pr_states if str(state).strip()}
        if 'OPEN' in normalized:
            return make_error(
                'pr_landing_state',
                f'Branch {branch!r} exists in no local ref, no origin ref and no PR head, yet an OPEN PR '
                f'names it as its head; the read is inconsistent',
                'branch_missing_but_pr_open',
            )
        if 'MERGED' in normalized:
            return {
                'status': 'success',
                'operation': 'pr_landing_state',
                'provider': 'github',
                'branch': branch,
                'tip_sha': None,
                'pushed': None,
                'pr_count': len(branch_pr_states),
                'landing_state': 'merged',
                'landing_states': list(LANDING_STATES),
            }
        return make_error(
            'pr_landing_state',
            f'branch_absent: branch {branch!r} exists in no local ref, no origin ref, and no MERGED or OPEN PR head',
        )

    # Push state informs only the no-PR verdicts (pushed_no_pr vs unpushed). It is
    # gathered unconditionally, but its unreadability is fatal only when the
    # verdict actually rests on it — a tip-matching merged/open PR needs no git.
    pushed_state, pushed_err = _branch_pushed_state(tip_sha)
    pushed_known = pushed_state is not None
    landing_state = derive_landing_state(tip_pr_states, bool(pushed_state))
    if landing_state in ('pushed_no_pr', 'unpushed') and not pushed_known:
        # pushed_err is set whenever pushed_state is None (the two-state contract
        # of _branch_pushed_state), so the verdict rests on push evidence we could
        # not read.
        assert pushed_err is not None  # narrowed by the contract above
        return pushed_err

    return {
        'status': 'success',
        'operation': 'pr_landing_state',
        'provider': 'github',
        'branch': branch,
        'tip_sha': tip_sha,
        'pushed': pushed_state if pushed_known else None,
        'pr_count': len(tip_pr_states),
        'landing_state': landing_state,
        # The verb's OWN declared population, so a consumer/test asserts against
        # this rather than a hand-copied list that could drift from the code.
        'landing_states': list(LANDING_STATES),
    }


def cmd_pr_reply(args: argparse.Namespace) -> dict:
    """Handle 'pr reply' — post a comment using the prepared body."""
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_reply', err)

    body, err_dict = read_and_consume_body(args.plan_id, BODY_KIND_PR_REPLY, getattr(args, 'slot', None))
    if err_dict or body is None:
        return make_error('pr_reply', (err_dict or {}).get('message', 'body not prepared'))

    gh_args = ['pr', 'comment', str(args.pr_number), '--body', body]
    returncode, stdout, stderr = github_ops.run_gh(gh_args)
    if returncode != 0:
        return make_error('pr_reply', 'Failed to post comment', stderr.strip())

    delete_consumed_body(args.plan_id, BODY_KIND_PR_REPLY, getattr(args, 'slot', None))
    return {
        'status': 'success',
        'operation': 'pr_reply',
        'pr_number': args.pr_number,
        'output': stdout.strip(),
    }


RESOLVE_THREAD_MUTATION = """
mutation($threadId: ID!) {
  resolveReviewThread(input: {threadId: $threadId}) {
    thread { id isResolved }
  }
}
"""


THREAD_REPLY_MUTATION = """
mutation($threadId: ID!, $body: String!) {
  addPullRequestReviewThreadReply(input: {pullRequestReviewThreadId: $threadId, body: $body}) {
    comment { id databaseId }
  }
}
"""


VIEWER_LOGIN_QUERY = """
query { viewer { login } }
"""


PENDING_REVIEWS_QUERY = """
query($owner: String!, $repo: String!, $pr: Int!) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $pr) {
      reviews(states: [PENDING], first: 20) {
        nodes { id author { login } }
      }
    }
  }
}
"""


def get_viewer_login() -> tuple[str | None, str]:
    """Return the authenticated viewer's login, or (None, error_message)."""
    returncode, data, err = github_ops.run_graphql(VIEWER_LOGIN_QUERY, {})
    if returncode != 0 or data is None:
        return None, err or 'Failed to resolve viewer login'
    try:
        login = data['viewer']['login']
    except (KeyError, TypeError):
        return None, 'viewer.login missing from GraphQL response'
    if not login:
        return None, 'viewer.login empty'
    return login, ''


def cmd_pr_resolve_thread(args: argparse.Namespace) -> dict:
    """Handle 'pr resolve-thread' subcommand - resolve a review thread."""
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_resolve_thread', err)

    returncode, data, err = github_ops.run_graphql(RESOLVE_THREAD_MUTATION, {'threadId': args.thread_id})
    if returncode != 0 or data is None:
        return make_error('pr_resolve_thread', f'Failed to resolve thread: {err}')

    return {
        'status': 'success',
        'operation': 'pr_resolve_thread',
        'thread_id': args.thread_id,
    }


def cmd_pr_thread_reply(args: argparse.Namespace) -> dict:
    """Handle 'pr thread-reply' subcommand - reply to a specific review thread.

    Uses addPullRequestReviewThreadReply which publishes replies immediately and
    takes a real review-thread node id (``PRRT_*``). No PR node-id lookup is
    needed — the thread already belongs to a PR. After a successful reply we
    verify that no PENDING review remains for the authenticated viewer; the
    presence of one indicates the reply silently landed in a draft review and
    callers need to recover it explicitly.
    """
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_thread_reply', err)

    body, err_dict = read_and_consume_body(args.plan_id, BODY_KIND_PR_THREAD_REPLY, getattr(args, 'slot', None))
    if err_dict:
        return make_error('pr_thread_reply', err_dict.get('message', 'body not prepared'))

    returncode, data, err = github_ops.run_graphql(
        THREAD_REPLY_MUTATION,
        {'threadId': args.thread_id, 'body': body},
    )
    if returncode != 0 or data is None:
        return make_error('pr_thread_reply', f'Failed to reply to thread: {err}')

    delete_consumed_body(args.plan_id, BODY_KIND_PR_THREAD_REPLY, getattr(args, 'slot', None))

    # Post-call regression check: a successful addPullRequestReviewThreadReply
    # must not leave a PENDING review owned by the current viewer. If it does,
    # the reply is queued into a draft review and is invisible to reviewers.
    viewer_login, viewer_err = get_viewer_login()
    if viewer_login is None:
        return make_error(
            'pr_thread_reply',
            f'Reply sent but viewer.login lookup failed: {viewer_err}',
        )

    owner, repo = github_ops.get_repo_info()
    if not owner or not repo:
        return make_error(
            'pr_thread_reply',
            'Reply sent but could not determine repository owner/name for PENDING-review check',
        )

    rc2, pending_data, pending_err = github_ops.run_graphql(
        PENDING_REVIEWS_QUERY,
        {'owner': owner, 'repo': repo, 'pr': args.pr_number},
    )
    if rc2 != 0 or pending_data is None:
        return make_error(
            'pr_thread_reply',
            f'Reply sent but PENDING-review check failed: {pending_err}',
        )

    try:
        pending_nodes = pending_data['repository']['pullRequest']['reviews']['nodes'] or []
    except (KeyError, TypeError):
        pending_nodes = []

    stuck = [n for n in pending_nodes if (n.get('author') or {}).get('login') == viewer_login]
    if stuck:
        stuck_ids = ', '.join(n.get('id', '<unknown>') for n in stuck)
        return make_error(
            'pr_thread_reply',
            (
                f'Reply queued into PENDING review owned by {viewer_login}; '
                f"run 'ci pr submit-review --review-id <id>' to publish it. "
                f'Stuck review id(s): {stuck_ids}'
            ),
            stuck_ids,
        )

    return {
        'status': 'success',
        'operation': 'pr_thread_reply',
        'pr_number': args.pr_number,
        'thread_id': args.thread_id,
    }


SUBMIT_REVIEW_MUTATION = """
mutation($reviewId: ID!, $event: PullRequestReviewEvent!) {
  submitPullRequestReview(input: {pullRequestReviewId: $reviewId, event: $event}) {
    pullRequestReview { id state }
  }
}
"""


def cmd_pr_submit_review(args: argparse.Namespace) -> dict:
    """Handle 'pr submit-review' subcommand - publish a pending review."""
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_submit_review', err)

    returncode, data, err = github_ops.run_graphql(
        SUBMIT_REVIEW_MUTATION,
        {'reviewId': args.review_id, 'event': args.event},
    )
    if returncode != 0 or data is None:
        return make_error('pr_submit_review', f'Failed to submit review: {err}')

    try:
        review = data['submitPullRequestReview']['pullRequestReview']
        review_id = review.get('id', args.review_id)
        state = review.get('state', 'unknown')
    except (KeyError, TypeError):
        return make_error('pr_submit_review', 'Malformed GraphQL response', str(data)[:200])

    return {
        'status': 'success',
        'operation': 'pr_submit_review',
        'review_id': review_id,
        'event': args.event,
        'state': state,
    }


def cmd_pr_reviews(args: argparse.Namespace) -> dict:
    """Handle 'pr reviews' subcommand."""
    # Check auth
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_reviews', err)

    # Get reviews
    returncode, stdout, stderr = github_ops.run_gh(['pr', 'view', str(args.pr_number), '--json', 'reviews'])
    if returncode != 0:
        return make_error('pr_reviews', f'Failed to get reviews for PR {args.pr_number}', stderr.strip())

    # Parse JSON
    try:
        data = json.loads(stdout)
        reviews = data.get('reviews', [])
    except json.JSONDecodeError:
        return make_error('pr_reviews', 'Failed to parse gh output', stdout[:100])

    review_list = [
        {
            'user': (r.get('author') or {}).get('login', 'unknown'),
            'state': r.get('state', 'UNKNOWN'),
            'submitted_at': r.get('submittedAt', '-'),
        }
        for r in reviews
    ]
    return {
        'status': 'success',
        'operation': 'pr_reviews',
        'pr_number': args.pr_number,
        'review_count': len(reviews),
        'reviews': review_list,
    }


def cmd_pr_comments(args: argparse.Namespace) -> dict:
    """Handle 'pr comments' subcommand - fetch inline code review comments.

    The display path: each body is flattened to one line so every comment stays one
    row of the printed table (``github_ops.flatten_comment_bodies``).
    """
    return github_ops.flatten_comment_bodies(github_ops.fetch_pr_comments_data(args.pr_number, args.unresolved_only))


def cmd_pr_wait_for_comments(args: argparse.Namespace) -> dict:
    """Handle 'pr wait-for-comments' — poll until a bot re-review lands or timeout.

    Consumed by workflow-pr-doctor's Automated Review Lifecycle Step 2, which needs
    a bounded wait rather than a blocking shell ``sleep``. Snapshots the
    unresolved-comment count and
    the wait-start time once, then polls on the standard CI interval and exits as
    soon as EITHER arm of the completion predicate fires, or the timeout is
    reached. Reuses the same ``poll_until`` helper that powers ``ci wait``:

    - **count-growth arm** — the unresolved count grows past the baseline. This is
      the only arm consulted for a bot that appends a NEW comment per review
      (``participation_requires_update: false``).
    - **movement arm** — a bot whose registry record declares
      ``participation_requires_update: true`` edited its persistent comment after
      the wait started (:func:`_detect_movement_bots`). Such a bot re-reviews in
      place, so the count never grows and the count arm alone can only ever run to
      the full timeout.

    A timeout is reported with :func:`_detector_answerability`, so an await whose
    observable could never have moved is distinguishable from one where the bots
    were simply silent.
    """
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_wait_for_comments', err)

    initial = github_ops.fetch_pr_comments_data(args.pr_number, unresolved_only=True)
    if initial.get('status') != 'success':
        return make_error(
            'pr_wait_for_comments',
            f'Initial unresolved-comment fetch failed for PR {args.pr_number}',
            str(initial.get('error', '')),
        )
    baseline = int(initial.get('unresolved') or 0)
    # Aware UTC, so every comparison against a ``_parse_iso`` result (which
    # normalizes a naive stamp to UTC) is aware-vs-aware and never raises.
    wait_start = datetime.now(UTC)

    def check_fn() -> tuple[bool, dict]:
        snapshot = github_ops.fetch_pr_comments_data(args.pr_number, unresolved_only=True)
        if snapshot.get('status') != 'success':
            return False, {
                'error': f'Unresolved-comment fetch failed for PR {args.pr_number}',
                'context': str(snapshot.get('error', '')),
            }
        # ``comments`` rides along on the SAME fetch the count comes from — no
        # second request. ``unresolved_only`` filters resolved review THREADS
        # only, so ``issue_comment`` records are always present.
        return True, {
            'unresolved': int(snapshot.get('unresolved') or 0),
            'comments': snapshot.get('comments') or [],
        }

    def is_complete_fn(data: dict) -> bool:
        if int(data.get('unresolved', 0)) > baseline:
            return True
        return bool(_detect_movement_bots(data.get('comments') or [], wait_start))

    result = github_ops.poll_until(check_fn, is_complete_fn, timeout=args.timeout, interval=args.interval)

    if 'error' in result:
        return make_error(
            'pr_wait_for_comments',
            result['error'],
            result.get('last_data', {}).get('context', ''),
        )

    final_count = int(result['last_data'].get('unresolved', baseline))
    # Recomputed from the snapshot the predicate itself settled on, so the report
    # names the bot whose edit actually ended the wait. Empty when the count arm
    # fired alone, or on a timeout.
    movement_matched_bots = _detect_movement_bots(result['last_data'].get('comments') or [], wait_start)
    detector_answerable, unanswerable_reason = _detector_answerability()

    # Per-bot rate-limit discriminator: after the poll settles, inspect each
    # REGISTERED bot's most recently written comment — the later of its
    # ``updated_at`` and ``created_at`` — for a rate-limit status notice. Best-effort
    # — a failed fetch leaves the default empty list and never alters poll
    # behaviour. An empty list means no registered bot is rate-limited.
    rate_limited_bots: list[dict] = []
    post = github_ops.fetch_pr_comments_data(args.pr_number)
    if post.get('status') == 'success':
        rate_limited_bots = _detect_rate_limited_bots(post.get('comments') or [])

    return {
        'status': 'success',
        'operation': 'pr_wait_for_comments',
        'pr_number': args.pr_number,
        'timed_out': result['timed_out'],
        'duration_sec': result['duration_sec'],
        'polls': result['polls'],
        'baseline_count': baseline,
        'final_count': final_count,
        'new_count': max(final_count - baseline, 0),
        'rate_limited_bots': rate_limited_bots,
        # Which bot's in-place edit ended the wait — arrival only, never a claim
        # about how well the diff was reviewed.
        'movement_matched_bots': movement_matched_bots,
        'detector_answerable': detector_answerable,
        'unanswerable_reason': unanswerable_reason,
    }


# ---------------------------------------------------------------------------
# Merge-shaped verb guards: base-branch queue preflight + post-merge corroboration
# ---------------------------------------------------------------------------
#
# Every merge-shaped verb in this module (``pr merge``, ``pr auto-merge``,
# ``pr safe-merge``, ``pr merge-queue``) carries two obligations, and neither is
# satisfiable from the ``gh`` exit code alone:
#
# 1. **Refuse an unsafe base.** On a base branch with a REQUIRED platform merge
#    queue, an immediate merge closes the PR unmerged instead of merging it (the
#    close-unmerged signature); conversely ``gh pr merge --auto`` silently degrades from
#    "enqueue into the queue" to "enable plain auto-merge" when the base has NO
#    queue configured. Both dispositions are properties of the PR's OWN base
#    branch, so every such verb probes that branch first and fails closed on any
#    resolution failure.
# 2. **Prove its own success claim.** A zero exit from ``gh`` means the command
#    was accepted, never that the merge landed. The accepted-not-landed signature is exactly a
#    verb that reported ``merged: true`` — and deleted the head branch — for a
#    merge that never happened. The claim is therefore established from a
#    post-merge RE-READ of provider state, BEFORE any follow-up call (notably
#    the branch-delete) can influence it.
#
# Both guards assert the MEANING of a value, never the mere presence of a key: a
# narrow ``'mergedAt' in payload`` style check passes on a wrongly-shaped record
# and reintroduces the defect it was meant to close.


def _resolve_base_queue_state(identifier: str, operation: str) -> tuple[str, str, str, dict | None]:
    """Resolve the PR's own base branch and probe that branch's merge-queue state.

    Returns ``(base_branch, discriminator, detail, None)`` on success, where
    ``discriminator`` is one of the ``MERGE_QUEUE_*`` constants, or
    ``('', '', '', error_dict)`` when the state could not be established.

    Probing the PR's OWN base branch — not the repository default branch — is
    load-bearing: a PR may target a non-default base whose merge-queue
    configuration differs, and every merge-shaped decision below is a property of
    the branch the PR will actually land on.

    Fails closed on every resolution failure (PR-view failure, empty base branch,
    unresolvable repo, auth-scope failure, malformed rules response): an unknown
    queue state is never silently read as "no queue".
    """
    preflight_view = github_ops.view_pr_data(head=identifier)
    if preflight_view.get('status') != 'success':
        return (
            '',
            '',
            '',
            make_error(
                operation,
                f'Could not resolve base branch for the merge-queue preflight of PR {identifier}',
                preflight_view.get('error', 'pr_view failed'),
            ),
        )

    base_branch = preflight_view.get('base_branch') or ''
    if not base_branch:
        return (
            '',
            '',
            '',
            make_error(
                operation,
                f'PR {identifier} view returned an empty base branch; refusing the merge-queue preflight',
            ),
        )

    owner, repo = github_ops.get_repo_info()
    if not owner or not repo:
        return (
            '',
            '',
            '',
            make_error(operation, 'Could not determine repository owner/name for the merge-queue preflight'),
        )

    discriminator, detail, mq_error, _merge_method = github_ops._probe_merge_queue_state(owner, repo, base_branch)
    if mq_error is not None:
        # Auth-scope failure, non-404 gh api error, or malformed rules response.
        return '', '', '', make_error(operation, mq_error, detail)
    return base_branch, discriminator, detail, None


def _refuse_on_required_merge_queue(identifier: str, operation: str) -> dict | None:
    """Return an error dict when an IMMEDIATE merge of ``identifier`` would be unsafe.

    Returns ``None`` when the merge may proceed. The refusal names BOTH remedies
    so the caller is never left with a bare error: route the PR through the queue,
    or reconcile the plan's ``use_merge_queue`` step param.
    """
    base_branch, discriminator, detail, err_dict = _resolve_base_queue_state(identifier, operation)
    if err_dict is not None:
        return err_dict
    if discriminator == MERGE_QUEUE_ELIGIBLE_CONFIGURED:
        return make_error(
            operation,
            f'PR {identifier} targets base branch {base_branch!r}, which has a required platform '
            f'merge queue — an immediate merge would close the PR unmerged. Route the PR '
            f'through the merge queue via "ci pr merge-queue", or reconcile the plan\'s '
            f'use_merge_queue step param via {STEWARD_COMMAND}.',
            detail,
        )
    # MERGE_QUEUE_ELIGIBLE_UNCONFIGURED / MERGE_QUEUE_INELIGIBLE /
    # MERGE_QUEUE_UNSUPPORTED all permit the immediate merge.
    return None


# The PR state that means "this PR was merged". Compared case-insensitively
# against the provider's own spelling rather than probed for presence.
_MERGED_STATE = 'MERGED'

# Merge strategies that replay the PR's head commits onto the base verbatim, so
# base-branch ancestry of the head SHA is a valid POSITIVE proof the merge
# landed. A SQUASH merge rewrites the branch into one new commit, so the head
# SHA never becomes an ancestor of the base — ancestry proves nothing there and
# is deliberately not consulted, which is why the strategy selects the evidence.
_ANCESTRY_CORROBORABLE_STRATEGIES = frozenset({'merge', 'rebase'})

# ``GET /compare/{base}...{head}`` statuses that mean the BASE already contains
# the head commit: ``identical`` (same commit) and ``behind`` (head is behind
# base, i.e. fully contained). ``ahead`` / ``diverged`` mean it does not.
_BASE_CONTAINS_HEAD_COMPARE_STATES = frozenset({'identical', 'behind'})


def _parse_merged_at(raw: str) -> datetime | None:
    """Parse a provider ``mergedAt`` stamp into a TIMEZONE-AWARE datetime.

    Returns ``None`` when ``raw`` is empty or unparseable — an absent or
    malformed timestamp is a NON-corroboration, never a wildcard that satisfies
    the check.

    The result is always aware: GitHub stamps are ``Z``-suffixed UTC, and a
    timezone-naive value (a provider or fixture that omits the offset) is
    normalized to UTC rather than returned naive. A naive datetime would raise
    ``TypeError`` the moment any caller compared it against an aware ``now()``,
    turning a corroboration check into a crash.
    """
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace('Z', '+00:00'))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _head_is_ancestor_of_base(head_sha: str, base_branch: str) -> tuple[bool, str]:
    """Return ``(base_contains_head, detail)`` from the REST compare endpoint.

    The secondary corroboration arm for the non-squash strategies: after a
    ``merge`` or ``rebase``, the PR's head commit is reachable from the base
    branch, so ``GET /compare/{base}...{head_sha}`` reporting ``identical`` or
    ``behind`` is positive evidence the commits landed.

    Fails closed — every failure (missing inputs, unresolvable repo, non-zero
    exit, unparseable payload, unexpected shape) returns ``False`` with a detail
    naming the failure, never a permissive default.
    """
    if not head_sha or not base_branch:
        return False, 'ancestry check unavailable: PR re-read returned no head SHA or no base branch'

    owner, repo = github_ops.get_repo_info()
    if not owner or not repo:
        return False, 'ancestry check unavailable: could not resolve repository owner/name'

    endpoint = f'repos/{owner}/{repo}/compare/{quote(base_branch, safe="")}...{quote(head_sha, safe="")}'
    returncode, stdout, stderr = github_ops.run_gh(['api', endpoint])
    if returncode != 0:
        return False, f'ancestry check failed: {stderr.strip()}'
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError:
        return False, f'ancestry check returned unparseable JSON: {stdout[:100]}'
    if not isinstance(payload, dict):
        return False, 'ancestry check returned a non-dictionary compare payload'

    compare_status = str(payload.get('status') or '').lower()
    if compare_status in _BASE_CONTAINS_HEAD_COMPARE_STATES:
        return True, f'base {base_branch} contains head {head_sha} (compare status={compare_status})'
    return False, (
        f'base {base_branch} does not contain head {head_sha} (compare status={compare_status or "unknown"})'
    )


def _corroborate_merge(identifier: str, strategy: str) -> tuple[bool, str]:
    """Return ``(merged, detail)`` established from a post-merge RE-READ of PR state.

    This is the single seam every merge-shaped verb uses to prove its own success
    claim, and it is deliberately NOT a presence check: it asserts that ``state``
    equals :data:`_MERGED_STATE` and that ``mergedAt`` parses to a real
    timezone-aware instant. A record carrying a ``mergedAt`` key whose value is
    ``null``, an empty string, or an unparseable stamp is a NON-corroboration.

    The evidence admitted is selected by ``strategy``:

    - every strategy is corroborated by ``state == MERGED`` AND a parseable
      ``mergedAt``;
    - ``merge`` / ``rebase`` (:data:`_ANCESTRY_CORROBORABLE_STRATEGIES`)
      ADDITIONALLY admit the ancestry arm (:func:`_head_is_ancestor_of_base`),
      because those strategies land the head commits on the base verbatim;
    - ``squash`` does NOT, because the squashed commit is a new object and the
      head SHA never becomes an ancestor of the base.

    Fails closed on every read/parse failure: an unobservable state is never a
    landed merge.
    """
    returncode, stdout, stderr = github_ops.run_gh(
        ['pr', 'view', identifier, '--json', 'state,mergedAt,baseRefName,headRefOid']
    )
    if returncode != 0:
        return False, f'post-merge PR re-read failed: {stderr.strip()}'
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        return False, f'post-merge PR re-read returned unparseable JSON: {stdout[:100]}'
    if not isinstance(data, dict):
        return False, 'post-merge PR re-read returned a non-dictionary payload'

    state = str(data.get('state') or '').upper()
    raw_merged_at = str(data.get('mergedAt') or '')
    merged_at = _parse_merged_at(raw_merged_at)
    if state == _MERGED_STATE and merged_at is not None:
        return True, f'state={state}, merged_at={merged_at.isoformat()}'

    primary_detail = f'state={state or "unknown"}, merged_at={raw_merged_at or "null"}'
    if strategy not in _ANCESTRY_CORROBORABLE_STRATEGIES:
        return False, primary_detail

    contained, ancestry_detail = _head_is_ancestor_of_base(
        str(data.get('headRefOid') or ''),
        str(data.get('baseRefName') or ''),
    )
    return contained, f'{primary_detail}, {ancestry_detail}'


def cmd_pr_merge(args: argparse.Namespace) -> dict:
    """Handle 'pr merge' subcommand - merge a pull request.

    Refuses an unsafe base and proves its own success claim, per the two
    obligations documented above :func:`_resolve_base_queue_state`:

    - **Base-branch merge-queue preflight** — the same guard ``pr safe-merge``
      carries, via the shared :func:`_refuse_on_required_merge_queue`. Without it
      this verb merges straight into the close-unmerged signature: on a base branch with a
      required queue, ``gh pr merge`` closes the PR unmerged.
    - **Post-merge corroboration** — ``merged`` is set ONLY from
      :func:`_corroborate_merge`, a re-read of provider state whose admitted
      evidence is selected by ``--strategy``. It is established BEFORE the
      branch-delete follow-up is allowed to run, so a merge that did not happen
      can never take the head branch down with it. A non-corroborated
      merge returns ``status: error`` and deletes nothing.

    When ``--delete-branch`` is requested, the merge is performed WITHOUT the
    ``--delete-branch`` pass-through to ``gh pr merge``; instead, after a
    CORROBORATED merge, the PR's head branch is deleted remotely via the
    ``cmd_branch_delete`` handler (REST ``DELETE /git/refs/heads/{branch}``).
    Local git state is never touched by this handler — callers who want a
    local branch gone must invoke ``git -C {path} branch -D`` separately.

    ``merged: true`` is reported on EVERY successful merge, independently of
    ``--delete-branch``: the verdict belongs to the merge, not to the optional
    branch-delete follow-up.

    On branch-delete failure after a corroborated merge, a compound result is
    returned with ``merged: true`` and ``branch_delete_error`` populated. The
    merge is NOT retried.
    """
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_merge', err)

    identifier, err_dict = github_ops._resolve_pr_identifier(args, 'pr_merge')
    if err_dict:
        return err_dict
    assert identifier is not None  # narrowing after err_dict guard

    # ``pr safe-merge`` runs this preflight itself before polling, then delegates
    # here; re-running it would pay a second round trip AND risk a divergent
    # second verdict if the queue is configured between the two probes. The
    # delegate namespace sets the skip flag; no CLI surface exposes it.
    if not getattr(args, 'skip_merge_queue_preflight', False):
        preflight_err = _refuse_on_required_merge_queue(identifier, 'pr_merge')
        if preflight_err is not None:
            return preflight_err

    gh_args = ['pr', 'merge', identifier, f'--{args.strategy}']

    returncode, stdout, stderr = github_ops.run_gh(gh_args)
    if returncode != 0:
        return make_error('pr_merge', f'Failed to merge PR {identifier}', stderr.strip())

    # Establish the merge verdict from provider state BEFORE the branch-delete
    # follow-up below can influence it. A zero exit above only means gh accepted
    # the command.
    merged, corroboration = _corroborate_merge(identifier, args.strategy)
    if not merged:
        return make_error(
            'pr_merge',
            f'PR {identifier} merge command succeeded but post-merge state does NOT corroborate a '
            f'merge — refusing to report merged and skipping the branch delete. Verify the '
            f'PR state; if its base branch requires the platform merge queue, route the PR via '
            f'"ci pr merge-queue" instead of an immediate merge.',
            corroboration,
        )

    result: dict = {
        'status': 'success',
        'operation': 'pr_merge',
        'pr_number': args.pr_number if args.pr_number else identifier,
        'strategy': args.strategy,
        'merged': True,
        'merge_corroboration': corroboration,
    }

    # Branch-delete is an optional follow-up. The merge is already corroborated;
    # we never retry the merge on branch-delete failure.
    if args.delete_branch:
        # Resolve the PR head branch name via existing PR metadata.
        # ``gh pr view`` accepts either a PR number or a branch name as the
        # positional, so ``identifier`` (already resolved) is passed through
        # directly.
        pr_view = github_ops.view_pr_data(head=identifier)
        if pr_view.get('status') != 'success':
            result['branch_delete_error'] = (
                f'Merge succeeded but could not resolve head branch for delete: '
                f'{pr_view.get("error", "pr_view failed")}'
            )
            return result

        head_branch = pr_view.get('head_branch') or ''
        if not head_branch:
            result['branch_delete_error'] = 'Merge succeeded but pr_view returned empty head_branch'
            return result

        # Invoke the branch_delete handler with a synthesized argparse.Namespace.
        delete_args = argparse.Namespace(branch=head_branch)
        delete_result = cmd_branch_delete(delete_args)
        if delete_result.get('status') != 'success':
            result['branch_delete_error'] = delete_result.get('error', f'Failed to delete remote branch {head_branch}')
            return result

        result['branch_deleted'] = head_branch
        result['already_gone'] = delete_result.get('already_gone', False)

    return result


def cmd_branch_delete(args: argparse.Namespace) -> dict:
    """Handle 'branch delete' subcommand - delete a remote branch via REST API.

    Uses the GitHub REST API endpoint ``DELETE /repos/{owner}/{repo}/git/refs/heads/{branch}``
    invoked through ``gh api``. The ``--remote-only`` flag is required and explicit:
    local branch management is out of scope and handled via ``git -C {path} branch``.

    HTTP semantics:
      - 204 No Content  → ``status: success`` (normal delete)
      - 404 Not Found   → ``status: success`` with ``already_gone: true``
        (branch does not exist remotely; deletion is idempotent).
      - 422 Unprocessable Entity → ``status: success`` with ``already_gone: true``
        (GitHub returns 422 when the ref is already gone; same idempotent semantics).
      - Anything else   → ``status: error``
    """
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('branch_delete', err)

    owner, repo = github_ops.get_repo_info()
    if not owner or not repo:
        return make_error('branch_delete', 'Failed to resolve repository owner/name from current cwd')

    branch = args.branch
    # URL-encode the branch segment so names like ``feature/x`` serialize as
    # ``feature%2Fx``. ``safe=''`` ensures ``/`` is encoded (mirrors the same
    # pattern used in gitlab_ops.py). Without this, branch names containing
    # ``/``, ``#``, ``?``, or other reserved characters would produce a
    # malformed REST path.
    branch_encoded = quote(branch, safe='')
    endpoint = f'repos/{owner}/{repo}/git/refs/heads/{branch_encoded}'
    returncode, _stdout, stderr = github_ops.run_gh(['api', '-X', 'DELETE', endpoint])
    if returncode != 0:
        stderr_text = stderr.strip()
        # gh api surfaces the HTTP status in stderr as "(HTTP 404)" / "(HTTP 422)".
        # Treat those as success (already gone) — deletion is idempotent by design.
        if 'HTTP 404' in stderr_text or 'HTTP 422' in stderr_text:
            return {
                'status': 'success',
                'operation': 'branch_delete',
                'branch': branch,
                'remote_only': True,
                'already_gone': True,
            }
        return make_error(
            'branch_delete',
            f'Failed to delete remote branch {branch}',
            stderr_text,
        )

    return {
        'status': 'success',
        'operation': 'branch_delete',
        'branch': branch,
        'remote_only': True,
        'already_gone': False,
    }


def cmd_pr_auto_merge(args: argparse.Namespace) -> dict:
    """Handle 'pr auto-merge' subcommand - schedule the PR to merge without waiting.

    ``gh pr merge --auto`` is ONE command with TWO dispositions, decided entirely
    by the PR's base branch: on a base with no merge queue it enables plain
    auto-merge, and on a base with a configured queue it ENQUEUES the PR into
    that queue instead. The exit code is identical either way, so a boolean
    derived from it alone cannot tell the two apart: it reads "auto-merge
    enabled" for a PR the platform actually placed on a merge queue.

    This verb therefore probes the base branch's queue state
    (:func:`_resolve_base_queue_state`) BEFORE returning and reports which
    disposition actually occurred in ``disposition``:

    - ``enabled`` — plain auto-merge was scheduled (no queue on the base);
    - ``enqueued`` — the base has a configured queue, so the PR joined it.

    The probe runs before the ``gh`` call: refusing to report blind is only
    possible if the state is known, and the probe is read-only, so establishing
    it first costs nothing and keeps the failure path free of side effects.
    Fails closed — an unresolvable queue state is an error, never a guessed
    disposition.

    The envelope carries NO ``enabled`` key and no alias for one: a bare boolean
    would report a disposition this verb cannot know from the exit code.

    On the ``enqueued`` disposition the envelope also carries an ADVISORY
    ``routing_note`` (:data:`ci_base.AUTO_MERGE_ROUTING_NOTE`). This verb is the
    one sanctioned exception to the closed dispatch set branch-cleanup.md
    declares, so the note reports the divergence rather than refusing it: the
    call still succeeds, and the enqueue is still the safe outcome.
    """
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_auto_merge', err)

    identifier, err_dict = github_ops._resolve_pr_identifier(args, 'pr_auto_merge')
    if err_dict:
        return err_dict
    assert identifier is not None  # narrowing after err_dict guard

    base_branch, discriminator, detail, probe_err = _resolve_base_queue_state(identifier, 'pr_auto_merge')
    if probe_err is not None:
        return probe_err

    gh_args = ['pr', 'merge', identifier, '--auto', f'--{args.strategy}']

    returncode, stdout, stderr = github_ops.run_gh(gh_args)
    if returncode != 0:
        return make_error('pr_auto_merge', f'Failed to schedule auto-merge for PR {identifier}', stderr.strip())

    disposition = 'enqueued' if discriminator == MERGE_QUEUE_ELIGIBLE_CONFIGURED else 'enabled'
    result: dict = {
        'status': 'success',
        'operation': 'pr_auto_merge',
        'pr_number': args.pr_number if args.pr_number else identifier,
        'base_branch': base_branch,
        'disposition': disposition,
        'disposition_detail': detail,
    }
    if discriminator == MERGE_QUEUE_ELIGIBLE_CONFIGURED:
        # Advisory only — this call SUCCEEDED and the enqueue is the safe
        # outcome. The note records that the documented routing would have
        # reached the queue through a different verb, so the divergence is
        # observable in the response rather than only in the routing table.
        # Turning it into a refusal would break the sanctioned
        # enqueue-via-auto-merge path this exception exists to preserve.
        result['routing_note'] = dict(AUTO_MERGE_ROUTING_NOTE)
    return result


# Mergeable states for which a normal merge will succeed. ``clean`` is the
# fully-ready state; ``unstable`` (non-required checks failing) and
# ``has_hooks`` (merge will fire post-merge hooks) are also mergeable per the
# GitHub mergeStateStatus contract. ``blocked`` / ``behind`` / ``dirty`` /
# ``unknown`` are NOT mergeable and keep the readiness poll running.
_SAFE_MERGE_READY_STATES = frozenset({'clean', 'unstable', 'has_hooks'})


def cmd_pr_safe_merge(args: argparse.Namespace) -> dict:
    """Handle 'pr safe-merge' subcommand - poll readiness then merge.

    Layer 1 (both providers): poll the PR's ``mergeStateStatus`` until it
    reaches a mergeable state, then delegate the actual merge (including the
    ``--delete-branch`` REST follow-up) to :func:`cmd_pr_merge`.

    Layer 2 (GitHub-only): when readiness stays ``blocked`` past the poll
    timeout AND ``--admin-merge-on-stuck-state`` is set AND every active
    ruleset requirement is provably met, fall back to ``gh pr merge --admin``.
    This targets GitHub's post-force-push ``mergeable_state: blocked``
    staleness, where the merge requirements are met but GitHub has not
    recomputed mergeability.

    Returns canonical TOON with ``operation: pr_safe_merge``, ``merge_path``
    (``polled_clean`` | ``admin_fallback``), ``polls``, and ``duration_sec``.
    """
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_safe_merge', err)

    identifier, err_dict = github_ops._resolve_pr_identifier(args, 'pr_safe_merge')
    if err_dict:
        return err_dict
    assert identifier is not None  # narrowing after err_dict guard

    # Base-branch-scoped merge-queue preflight (guards the close-unmerged signature: an
    # immediate merge on a branch with a REQUIRED platform merge queue closes
    # the PR unmerged instead of merging it). Shared with ``cmd_pr_merge`` — see
    # :func:`_refuse_on_required_merge_queue`, which probes the PR's OWN base
    # branch and fails closed on any resolution failure.
    preflight_err = _refuse_on_required_merge_queue(identifier, 'pr_safe_merge')
    if preflight_err is not None:
        return preflight_err

    # Layer 1 — poll readiness via the shared poll_until helper.
    def check_fn() -> tuple[bool, dict]:
        data = github_ops.view_pr_data(head=identifier)
        if data.get('status') != 'success':
            return False, {'error': data.get('error', 'pr_view failed')}
        return True, data

    def is_ready(data: dict) -> bool:
        return data.get('merge_state') in _SAFE_MERGE_READY_STATES

    poll_result = github_ops.poll_until(
        check_fn,
        is_ready,
        timeout=args.poll_timeout,
        interval=args.poll_interval,
    )

    polls = poll_result.get('polls', 0)
    duration_sec = poll_result.get('duration_sec', 0)

    # A check_fn failure (PR not found / auth) is propagated immediately.
    if poll_result.get('error'):
        return make_error('pr_safe_merge', f'Readiness poll failed for PR {identifier}', poll_result['error'])

    last_state = (poll_result.get('last_data') or {}).get('merge_state', 'unknown')

    if not poll_result.get('timed_out'):
        # Readiness reached — delegate to the normal merge path.
        merge_result = cmd_pr_merge(_safe_merge_delegate_ns(args))
        if merge_result.get('status') != 'success':
            # Normalize the delegated failure to this verb's operation so the
            # safe-merge response contract holds for downstream consumers.
            return make_error(
                'pr_safe_merge',
                merge_result.get('error', f'Failed to merge PR {identifier}'),
                merge_result.get('context', ''),
            )
        # Post-merge verification, POSITIVE. A guard that only rejects the single
        # known-bad ``state == closed`` admits every OTHER non-merged state — a PR
        # left ``open``, a state the provider newly introduces, or an unreadable
        # one — as a merge. The delegate establishes the verdict from a post-merge
        # re-read (:func:`_corroborate_merge`) and returns ``status: error`` on
        # anything short of it, so a delegated success carries a corroborated
        # ``merged is True``. Assert that exact value rather than its mere presence.
        if merge_result.get('merged') is not True:
            return make_error(
                'pr_safe_merge',
                f'PR {identifier} merge reported success but was NOT corroborated as merged. This '
                f'base branch likely requires the platform merge queue; route the PR via '
                f'"ci pr merge-queue" instead of an immediate merge.',
                str(merge_result.get('merge_corroboration') or 'no corroboration recorded'),
            )
        merge_result['operation'] = 'pr_safe_merge'
        merge_result['merge_path'] = 'polled_clean'
        merge_result['polls'] = polls
        merge_result['duration_sec'] = duration_sec
        # Prefer the integer PR number resolved during polling over the branch
        # name cmd_pr_merge echoes back when --head was used.
        merge_result['pr_number'] = (poll_result.get('last_data') or {}).get('pr_number') or merge_result.get(
            'pr_number'
        )
        return merge_result

    # Timed out while not ready. Layer 2 admin fallback is GitHub-only and
    # gated by the knob plus a provably-met ruleset.
    if not args.admin_merge_on_stuck_state:
        return make_error(
            'pr_safe_merge',
            f'PR {identifier} not mergeable after poll timeout (merge_state={last_state}); '
            'admin fallback not enabled (--admin-merge-on-stuck-state)',
        )

    if last_state != 'blocked':
        return make_error(
            'pr_safe_merge',
            f'PR {identifier} not mergeable after poll timeout (merge_state={last_state}); '
            'admin fallback applies only to a stuck blocked state',
        )

    gate_ok, gate_reason = github_ops._safe_merge_stuck_state_gate(identifier)
    if not gate_ok:
        return make_error(
            'pr_safe_merge',
            f'PR {identifier} stuck blocked but ruleset requirements not provably met; '
            f'refusing admin fallback: {gate_reason}',
        )

    # Every requirement provably met — perform the admin merge.
    returncode, _stdout, stderr = github_ops.run_gh(['pr', 'merge', identifier, '--admin', f'--{args.strategy}'])
    if returncode != 0:
        return make_error('pr_safe_merge', f'Admin merge failed for PR {identifier}', stderr.strip())

    # The admin fallback does NOT go through cmd_pr_merge, so it carries its own
    # corroboration — identically established, and BEFORE the branch-delete
    # follow-up below can influence it. An admin merge that did not land must
    # never take the head branch down with it.
    merged, corroboration = _corroborate_merge(identifier, args.strategy)
    if not merged:
        return make_error(
            'pr_safe_merge',
            f'Admin merge of PR {identifier} succeeded but post-merge state does NOT corroborate a '
            f'merge — refusing to report merged and skipping the branch delete.',
            corroboration,
        )

    result: dict = {
        'status': 'success',
        'operation': 'pr_safe_merge',
        'pr_number': (poll_result.get('last_data') or {}).get('pr_number')
        or (args.pr_number if args.pr_number else identifier),
        'strategy': args.strategy,
        'merge_path': 'admin_fallback',
        'polls': polls,
        'duration_sec': duration_sec,
        'merged': True,
        'merge_corroboration': corroboration,
    }

    # Reuse the same REST-delete follow-up as the normal merge path.
    if args.delete_branch:
        pr_view = github_ops.view_pr_data(head=identifier)
        if pr_view.get('status') != 'success':
            result['branch_delete_error'] = (
                f'Merge succeeded but could not resolve head branch for delete: '
                f'{pr_view.get("error", "pr_view failed")}'
            )
            return result
        head_branch = pr_view.get('head_branch') or ''
        if not head_branch:
            result['branch_delete_error'] = 'Merge succeeded but pr_view returned empty head_branch'
            return result
        delete_result = cmd_branch_delete(argparse.Namespace(branch=head_branch))
        if delete_result.get('status') != 'success':
            result['branch_delete_error'] = delete_result.get('error', f'Failed to delete remote branch {head_branch}')
            return result
        result['branch_deleted'] = head_branch
        result['already_gone'] = delete_result.get('already_gone', False)

    return result


def _safe_merge_delegate_ns(args: argparse.Namespace) -> argparse.Namespace:
    """Synthesize the argparse.Namespace cmd_pr_merge expects from safe-merge args.

    cmd_pr_merge reads ``pr_number``, ``head``, ``strategy``, and
    ``delete_branch`` and re-resolves the PR identifier itself, so only those
    four are forwarded from the caller's own args.

    ``skip_merge_queue_preflight`` is set because safe-merge has ALREADY run the
    base-branch queue preflight before polling. Re-running it inside the delegate
    would pay a second round trip and, worse, could return a divergent verdict if
    the queue were configured during the readiness poll — refusing a merge that
    the caller's own preflight cleared. It is an internal delegation flag with no
    CLI surface; every other caller of ``cmd_pr_merge`` leaves it unset and gets
    the preflight.
    """
    return argparse.Namespace(
        pr_number=args.pr_number,
        head=args.head,
        strategy=args.strategy,
        delete_branch=args.delete_branch,
        skip_merge_queue_preflight=True,
    )


#: ``enqueued`` value for an enqueue call the platform ACCEPTED whose effect —
#: the PR's own membership in the base branch's merge queue — could not be
#: observed. Never ``True``: an accepted call is not an observed membership.
ENQUEUED_INDETERMINATE = 'indeterminate'

#: ``enqueue_unobserved_reason`` values — why an accepted enqueue is reported
#: ``indeterminate`` rather than ``True``.
#:
#: ``membership_read_failed`` — the queue-membership read itself failed (repo
#: unresolvable, GraphQL error, no ``mergeQueue`` object, or an entries page
#: missing its ``nodes`` list or ``pageInfo`` object).
ENQUEUE_UNOBSERVED_READ_FAILED = 'membership_read_failed'
#: ``pr_not_listed`` — the entry list was read to its end and does not list the PR,
#: and the PR's own state carries neither a ``mergeQueueEntry`` nor an
#: ``autoMergeRequest`` (or could not be read). Not a negative either: the queue may
#: already have merged or ejected it.
ENQUEUE_UNOBSERVED_NOT_LISTED = 'pr_not_listed'
#: ``auto_merge_armed_awaiting_checks`` — the entry list does not list the PR and
#: the PR's own state carries no ``mergeQueueEntry``, but it does carry an
#: ``autoMergeRequest``: ``gh pr merge --auto`` armed auto-merge, and GitHub adds
#: the PR to the queue once its required checks pass (the admission can also lag
#: the call). An armed auto-merge is NOT a membership, so it never yields
#: ``enqueued: true``.
ENQUEUE_UNOBSERVED_AUTO_MERGE_ARMED = 'auto_merge_armed_awaiting_checks'
#: ``entries_incomplete`` — the entry list could not be read to its end (a page
#: reported more entries but no advancing cursor, or its ``pageInfo`` carried
#: no boolean ``hasNextPage``), so an absence proves nothing.
ENQUEUE_UNOBSERVED_INCOMPLETE = 'entries_incomplete'

#: Page size of one ``mergeQueue.entries`` read. A page size, never a ceiling:
#: the read follows ``pageInfo`` to the end of the list.
_MERGE_QUEUE_ENTRIES_PAGE_SIZE = 100

# The repo-level queue membership read. ``mergeStateStatus`` on the PR is NOT a
# substitute — it reads ``CLEAN`` while the PR is genuinely queued — so the only
# observation of membership is the queue's own entry list for the PR's base branch.
MERGE_QUEUE_ENTRIES_QUERY = """
query($owner: String!, $repo: String!, $branch: String!, $first: Int!, $cursor: String) {
  repository(owner: $owner, name: $repo) {
    mergeQueue(branch: $branch) {
      entries(first: $first, after: $cursor) {
        totalCount
        pageInfo { hasNextPage endCursor }
        nodes { position pullRequest { number headRefName } }
      }
    }
  }
}
"""


def _read_queue_membership(base_branch: str, pr_number: str | None, head_branch: str | None) -> tuple[bool, str, str]:
    """Return ``(observed, unobserved_reason, observation)`` from the base branch's queue entries.

    The PR is matched by the selector the caller supplied — its number when the
    verb was called with ``--pr-number``, its head branch when called with
    ``--head`` — so a match never rests on reinterpreting one as the other.

    ``observed`` is True ONLY when an entry for the PR was read. Every other
    outcome is unobserved and names why (``ENQUEUE_UNOBSERVED_*``): a failed
    read, a list that could not be read to its end, and a complete list that does
    not carry the PR. None of them is evidence the PR is absent from the queue, so
    none of them may be reported as a membership. ``observation`` names the read
    and what it saw, on every path.
    """
    owner, repo = github_ops.get_repo_info()
    if not owner or not repo:
        return False, ENQUEUE_UNOBSERVED_READ_FAILED, 'mergeQueue read skipped: repository owner/name unresolvable'

    read_name = f'mergeQueue(branch: {base_branch}).entries'
    listed = 0
    cursor: str | None = None
    while True:
        variables: dict = {'owner': owner, 'repo': repo, 'branch': base_branch, 'first': _MERGE_QUEUE_ENTRIES_PAGE_SIZE}
        if cursor:
            variables['cursor'] = cursor
        returncode, data, err = github_ops.run_graphql(MERGE_QUEUE_ENTRIES_QUERY, variables)
        if returncode != 0 or data is None:
            return False, ENQUEUE_UNOBSERVED_READ_FAILED, f'{read_name} read failed: {err}'
        try:
            queue = data['repository']['mergeQueue']
        except (KeyError, TypeError):
            return False, ENQUEUE_UNOBSERVED_READ_FAILED, f'{read_name} read returned no repository.mergeQueue'
        if not isinstance(queue, dict):
            return False, ENQUEUE_UNOBSERVED_READ_FAILED, f'{read_name} read returned no merge queue for the branch'
        entries = queue.get('entries')
        nodes = entries.get('nodes') if isinstance(entries, dict) else None
        page_info = entries.get('pageInfo') if isinstance(entries, dict) else None
        if not isinstance(nodes, list) or not isinstance(page_info, dict):
            return False, ENQUEUE_UNOBSERVED_READ_FAILED, f'{read_name} read returned a malformed entries page'

        for node in nodes:
            pull_request = node.get('pullRequest') if isinstance(node, dict) else None
            if not isinstance(pull_request, dict):
                continue
            listed += 1
            if pr_number is not None:
                matched = str(pull_request.get('number')) == pr_number
            else:
                matched = pull_request.get('headRefName') == head_branch
            if matched:
                return True, '', f'{read_name} lists the PR at position {node.get("position")}'

        has_next_page = page_info.get('hasNextPage')
        if has_next_page is False:
            return (
                False,
                ENQUEUE_UNOBSERVED_NOT_LISTED,
                f'{read_name} read to its end ({listed} entries); PR not listed',
            )
        if has_next_page is not True:
            return (
                False,
                ENQUEUE_UNOBSERVED_INCOMPLETE,
                f'{read_name} page carried no readable hasNextPage after {listed} entries',
            )
        next_cursor = page_info.get('endCursor')
        if not next_cursor or next_cursor == cursor:
            return (
                False,
                ENQUEUE_UNOBSERVED_INCOMPLETE,
                f'{read_name} reported further entries but no advancing cursor after {listed} entries',
            )
        cursor = next_cursor


# The PR's OWN queue state, read by number when the queue's entry list does not
# list it: the entry list can lag an admission, and an armed auto-merge whose
# required checks have not passed yet is not in the list at all.
PULL_REQUEST_QUEUE_STATE_QUERY = """
query($owner: String!, $repo: String!, $number: Int!) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $number) {
      state
      autoMergeRequest { enabledAt }
      mergeQueueEntry { position state }
    }
  }
}
"""


def _read_unlisted_pr_queue_state(pr_number: str | None) -> tuple[bool, str, str]:
    """Return ``(observed, unobserved_reason, observation)`` from the PR's own queue state.

    Called only after the queue's entry list was read to its end without the PR.
    ``pr_number`` selects the PR; ``None`` means the number could not be resolved.

    - a non-null ``mergeQueueEntry`` is an observed membership (``observed`` True);
    - a null entry beside a non-null ``autoMergeRequest`` is
      :data:`ENQUEUE_UNOBSERVED_AUTO_MERGE_ARMED` — armed, not a membership;
    - neither, or a PR state that could not be read, keeps
      :data:`ENQUEUE_UNOBSERVED_NOT_LISTED`, so a failed read never reads as armed
      or as a membership.
    """
    if pr_number is None:
        return False, ENQUEUE_UNOBSERVED_NOT_LISTED, 'pullRequest read skipped: PR number unresolvable'
    owner, repo = github_ops.get_repo_info()
    if not owner or not repo:
        return False, ENQUEUE_UNOBSERVED_NOT_LISTED, 'pullRequest read skipped: repository owner/name unresolvable'
    read_name = f'pullRequest(number: {pr_number})'
    try:
        number = int(pr_number)
    except ValueError:
        return False, ENQUEUE_UNOBSERVED_NOT_LISTED, f'{read_name} read skipped: PR number is not an integer'
    returncode, data, err = github_ops.run_graphql(
        PULL_REQUEST_QUEUE_STATE_QUERY, {'owner': owner, 'repo': repo, 'number': number}
    )
    if returncode != 0 or data is None:
        return False, ENQUEUE_UNOBSERVED_NOT_LISTED, f'{read_name} read failed: {err}'
    try:
        pull_request = data['repository']['pullRequest']
    except (KeyError, TypeError):
        pull_request = None
    if not isinstance(pull_request, dict):
        return False, ENQUEUE_UNOBSERVED_NOT_LISTED, f'{read_name} read returned no repository.pullRequest'
    entry = pull_request.get('mergeQueueEntry')
    if isinstance(entry, dict):
        return (
            True,
            '',
            f'{read_name}.mergeQueueEntry lists the PR at position {entry.get("position")} (state {entry.get("state")})',
        )
    if isinstance(pull_request.get('autoMergeRequest'), dict):
        return (
            False,
            ENQUEUE_UNOBSERVED_AUTO_MERGE_ARMED,
            f'{read_name} carries an autoMergeRequest and no mergeQueueEntry',
        )
    return (
        False,
        ENQUEUE_UNOBSERVED_NOT_LISTED,
        f'{read_name} carries neither a mergeQueueEntry nor an autoMergeRequest',
    )


def _unlisted_pr_number(args: argparse.Namespace, identifier: str) -> str | None:
    """The PR number for the PR-state read: ``--pr-number``, else the number ``pr view`` resolves for ``--head``."""
    if args.pr_number:
        return str(args.pr_number)
    view = github_ops.view_pr_data(head=identifier)
    number = view.get('pr_number') if view.get('status') == 'success' else None
    return str(number) if number else None


def cmd_pr_merge_queue(args: argparse.Namespace) -> dict:
    """Handle 'pr merge-queue' subcommand — enqueue the PR into the GitHub merge queue.

    GitHub's merge queue is engaged by enabling auto-merge on a PR whose target
    branch has a merge queue configured in branch protection: ``gh pr merge
    --auto`` adds the PR to the queue, and the platform re-tests-and-merges it
    against the latest base. This serializes a truly-external commit (e.g. a
    dependabot merge to the base) that the session-scoped merge mutex cannot,
    closing the residual staleness gap the mutex leaves open. It composes with
    the widened mutex: the mutex guards the pre-enqueue rebase/force-push window;
    the merge queue serializes the merge itself at the platform.

    **The base-branch probe is the PRE-CONDITION.** ``gh pr merge --auto`` exits
    zero whether or not the base branch has a queue: with no queue it quietly
    enables PLAIN auto-merge, a different disposition entirely. This verb probes
    the PR's own base branch (:func:`_resolve_base_queue_state`) BEFORE the call
    and refuses with ``status: error`` naming BOTH remedies when that branch has
    no configured queue — on an unconfigured base the call would have scheduled
    the PR to merge outside the queue the caller asked for. The probe's detail is
    returned as ``queue_precondition``.

    **``enqueued: true`` is observed, never inferred.** An accepted ``gh`` call
    and an active queue rule together still say nothing about whether THIS PR is
    in the queue. After the call the verb reads the base branch's queue entries
    (:func:`_read_queue_membership`, paginated to the end of the list) and
    reports:

    - ``enqueued: true`` — an entry for the PR was read;
    - ``enqueued: indeterminate`` — the call was accepted but membership could not
      be observed; ``enqueue_unobserved_reason`` names why (the read failed, the
      list could not be read to its end, the PR has armed auto-merge awaiting its
      required checks, or the complete list does not carry the PR).
      ``status`` stays ``success``: the enqueue itself was accepted.

    When the complete list does not carry the PR, the PR's own state is read by
    number (:func:`_read_unlisted_pr_queue_state`) before settling on
    ``pr_not_listed``: a ``mergeQueueEntry`` there is an observed membership
    (``enqueued: true``), and an ``autoMergeRequest`` without one is
    ``auto_merge_armed_awaiting_checks`` — ``gh pr merge --auto`` only arms
    auto-merge while required checks are pending, and GitHub admits the PR to the
    queue after they pass. An armed auto-merge is never reported as a membership.

    ``enqueue_observation`` names the read(s) and what they saw on both paths.
    ``mergeStateStatus`` is not consulted — it reads ``CLEAN`` while queued.
    """
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_merge_queue', err)

    identifier, err_dict = github_ops._resolve_pr_identifier(args, 'pr_merge_queue')
    if err_dict:
        return err_dict
    assert identifier is not None  # narrowing after err_dict guard

    base_branch, discriminator, detail, probe_err = _resolve_base_queue_state(identifier, 'pr_merge_queue')
    if probe_err is not None:
        return probe_err
    if discriminator != MERGE_QUEUE_ELIGIBLE_CONFIGURED:
        return make_error(
            'pr_merge_queue',
            f'PR {identifier} targets base branch {base_branch!r}, which has NO platform merge queue '
            f'configured — enqueuing would silently enable plain auto-merge instead. Remedies: '
            f'(a) run "{STEWARD_COMMAND} -> Configuration -> Merge Queue" to provision the merge '
            f"queue on that branch, or (b) disable the plan's use_merge_queue step param to merge "
            f'immediately via "ci pr safe-merge".',
            detail,
        )

    # The enqueue command is exactly ``gh pr merge --auto``. Neither --strategy
    # nor --delete-branch is forwarded: the merge queue's own branch-protection
    # configuration dictates the merge method, and GitHub rejects
    # --delete-branch when a merge queue is enabled ("Cannot use --delete-branch
    # when merge queue enabled") — the platform auto-deletes the head branch
    # after the queue merge, so the flag is both rejected and redundant.
    gh_args = ['pr', 'merge', identifier, '--auto']
    returncode, _stdout, stderr = github_ops.run_gh(gh_args)
    if returncode != 0:
        return make_error(
            'pr_merge_queue',
            f'Failed to enqueue PR {identifier} into the merge queue',
            stderr.strip(),
        )

    observed, unobserved_reason, observation = _read_queue_membership(
        base_branch,
        str(args.pr_number) if args.pr_number else None,
        None if args.pr_number else identifier,
    )
    if unobserved_reason == ENQUEUE_UNOBSERVED_NOT_LISTED:
        observed, unobserved_reason, pr_observation = _read_unlisted_pr_queue_state(
            _unlisted_pr_number(args, identifier)
        )
        observation = f'{observation}; {pr_observation}'
    result: dict = {
        'status': 'success',
        'operation': 'pr_merge_queue',
        'pr_number': args.pr_number if args.pr_number else identifier,
        'base_branch': base_branch,
        'enqueued': True if observed else ENQUEUED_INDETERMINATE,
        'enqueue_observation': observation,
        'queue_precondition': detail,
    }
    if not observed:
        result['enqueue_unobserved_reason'] = unobserved_reason
    return result


# ---------------------------------------------------------------------------
# Merge-queue state read (`pr queue-state`) and settle wait
# (`pr wait-for-queue-settle`)
# ---------------------------------------------------------------------------
#
# ``pr merge-queue`` reports the outcome of ONE enqueue call. These two verbs
# answer the question that follows it: where is the PR now, and has it left the
# queue. Both are built on one observation (:func:`_observe_pr_queue_state`), so
# the single read and every poll of the wait report the same fields derived the
# same way.

#: The value of a tri-state field whose read failed or could not be completed.
#: Never ``False``: a membership, an armed auto-merge or a merge-group run that
#: could not be read is unknown, not absent.
QUEUE_READ_INDETERMINATE = 'indeterminate'

#: The PR states the observation reports, as ``view_pr_data`` spells them.
QUEUE_PR_STATE_OPEN = 'open'
QUEUE_PR_STATE_MERGED = 'merged'
QUEUE_PR_STATE_CLOSED = 'closed'
QUEUE_PR_STATES = frozenset({QUEUE_PR_STATE_OPEN, QUEUE_PR_STATE_MERGED, QUEUE_PR_STATE_CLOSED})

#: ``settle`` values of ``pr wait-for-queue-settle`` — a closed set.
QUEUE_SETTLE_MERGED = 'merged'
QUEUE_SETTLE_CLOSED = 'closed'
QUEUE_SETTLE_DEQUEUED = 'dequeued'
QUEUE_SETTLE_TIMEOUT = 'timeout'
QUEUE_SETTLES = (QUEUE_SETTLE_MERGED, QUEUE_SETTLE_CLOSED, QUEUE_SETTLE_DEQUEUED, QUEUE_SETTLE_TIMEOUT)

#: The error code both verbs return when the PR itself could not be read.
PR_READ_FAILED = 'pr_read_failed'

#: Status and conclusion of a merge-group workflow run that ran to its end and
#: passed, as ``gh run list`` spells them.
_RUN_STATUS_COMPLETED = 'completed'
_RUN_CONCLUSION_SUCCESS = 'success'


def _read_pr_queue_entry(pr_number: int) -> tuple[dict, str]:
    """Return the PR's own queue fields and the observation naming the read.

    Reads :data:`PULL_REQUEST_QUEUE_STATE_QUERY` — the same read ``pr
    merge-queue`` performs for an unlisted PR — and reports ``in_queue``,
    ``queue_position``, ``queue_entry_state`` and ``auto_merge_armed``.

    A read that fails, or returns no ``pullRequest`` object, reports
    ``in_queue`` and ``auto_merge_armed`` as :data:`QUEUE_READ_INDETERMINATE`.
    Neither is ever ``False`` on that path: a failed read is not evidence that
    the PR is outside the queue.
    """
    unread = {
        'in_queue': QUEUE_READ_INDETERMINATE,
        'queue_position': None,
        'queue_entry_state': None,
        'auto_merge_armed': QUEUE_READ_INDETERMINATE,
    }
    read_name = f'pullRequest(number: {pr_number})'
    owner, repo = github_ops.get_repo_info()
    if not owner or not repo:
        return unread, f'{read_name} read skipped: repository owner/name unresolvable'
    returncode, data, err = github_ops.run_graphql(
        PULL_REQUEST_QUEUE_STATE_QUERY, {'owner': owner, 'repo': repo, 'number': pr_number}
    )
    if returncode != 0 or data is None:
        return unread, f'{read_name} read failed: {err}'
    try:
        pull_request = data['repository']['pullRequest']
    except (KeyError, TypeError):
        pull_request = None
    if not isinstance(pull_request, dict):
        return unread, f'{read_name} read returned no repository.pullRequest'

    auto_merge_armed = isinstance(pull_request.get('autoMergeRequest'), dict)
    entry = pull_request.get('mergeQueueEntry')
    if isinstance(entry, dict):
        return (
            {
                'in_queue': True,
                'queue_position': entry.get('position'),
                'queue_entry_state': entry.get('state'),
                'auto_merge_armed': auto_merge_armed,
            },
            f'{read_name}.mergeQueueEntry lists the PR at position {entry.get("position")} '
            f'(state {entry.get("state")})',
        )
    return (
        {
            'in_queue': False,
            'queue_position': None,
            'queue_entry_state': None,
            'auto_merge_armed': auto_merge_armed,
        },
        f'{read_name} carries no mergeQueueEntry and {"an" if auto_merge_armed else "no"} autoMergeRequest',
    )


def _merge_group_run_for_pr(pr_number: int) -> tuple[dict, str]:
    """Return the ``merge_group_run`` block for the PR and the observation naming the read.

    The block describes the NEWEST ``merge_group``-event workflow run whose head
    branch belongs to the PR. A merge group is ASSUMED to run on a temporary
    branch named ``gh-readonly-queue/{base}/pr-{number}-{sha}`` — not verified
    against a live merge queue; the consequence is stated in
    ``plan-orchestrator/workflow/land.md`` Step 7 — so a run belongs to the PR
    when its head branch carries the ``pr-{number}-`` segment.

    ``found`` is tri-state. ``True`` carries the run's ``run_id``, ``status``,
    ``conclusion`` and ``url``. ``False`` means the run list was read to its end
    and holds no run for the PR. :data:`QUEUE_READ_INDETERMINATE` means the list
    could not be read, or it was cut off at the read's bound without a match — in
    which case an older run may exist and its absence is not established.
    """
    unread = {'found': QUEUE_READ_INDETERMINATE, 'run_id': None, 'status': None, 'conclusion': None, 'url': None}
    ok, runs, err = github_ops.list_merge_group_runs()
    if not ok:
        return unread, f'merge_group run list read failed: {err}'

    segment = re.compile(rf'(?:^|/)pr-{pr_number}-')
    matching = [run for run in runs if isinstance(run.get('headBranch'), str) and segment.search(run['headBranch'])]
    if not matching:
        if len(runs) >= github_ops.MERGE_GROUP_RUN_LIST_LIMIT:
            return (
                unread,
                f'merge_group run list reached its bound of {github_ops.MERGE_GROUP_RUN_LIST_LIMIT} runs '
                f'with none for the PR; older runs were not read',
            )
        return (
            {'found': False, 'run_id': None, 'status': None, 'conclusion': None, 'url': None},
            f'merge_group run list read to its end ({len(runs)} runs); none belongs to the PR',
        )

    newest = max(matching, key=lambda run: str(run.get('createdAt') or ''))
    status = str(newest.get('status') or '').lower() or None
    conclusion = str(newest.get('conclusion') or '').lower() or None
    return (
        {
            'found': True,
            'run_id': newest.get('databaseId'),
            'status': status,
            'conclusion': conclusion,
            'url': newest.get('url') or None,
        },
        f'newest merge_group run {newest.get("databaseId")} for the PR is '
        f'{status or "of unknown status"} with {conclusion or "no"} conclusion',
    )


def _observe_pr_queue_state(pr_number: int) -> tuple[bool, dict]:
    """Observe the PR's merge-queue state once; return ``(ok, data)`` in ``poll_until``'s shape.

    ``ok`` is False only when the PR itself could not be read — ``pr view``
    failed, or reported a state outside :data:`QUEUE_PR_STATES` — and ``data``
    then carries ``error`` and ``context`` for the caller's
    :data:`PR_READ_FAILED` return. A failed queue or run read does NOT make the
    observation fail: it is reported inside the observation as
    :data:`QUEUE_READ_INDETERMINATE`, because the PR state beside it is still a
    real answer.

    On success ``data`` carries ``pr_state``, ``merge_commit_sha`` (``None`` when
    the PR has no landing commit), ``in_queue``, ``queue_position``,
    ``queue_entry_state``, ``auto_merge_armed``, the ``merge_group_run`` block
    and ``observation``, which names each read and what it saw.
    """
    view = github_ops.view_pr_data(head=str(pr_number))
    if view.get('status') != 'success':
        return False, {
            'error': str(view.get('error') or 'pr view failed'),
            'context': str(view.get('context') or view.get('error_cause') or ''),
        }
    pr_state = str(view.get('state') or '')
    if pr_state not in QUEUE_PR_STATES:
        return False, {
            'error': f'PR {pr_number} reported state {pr_state!r}, which is none of open / merged / closed',
            'context': '',
        }

    entry, entry_observation = _read_pr_queue_entry(pr_number)
    run, run_observation = _merge_group_run_for_pr(pr_number)
    return True, {
        'pr_state': pr_state,
        'merge_commit_sha': view.get('merge_commit_sha'),
        **entry,
        'merge_group_run': run,
        'observation': f'{entry_observation}; {run_observation}',
    }


def _failed_run_id(data: dict) -> int | str | None:
    """Return the ``run_id`` of an observation's merge-group run when that run has FAILED.

    A run counts only when it was found, completed, and concluded with anything
    but success. A run still in progress, a run that succeeded, an unread run
    list, and a failed run carrying no id all return ``None``.
    """
    run = data.get('merge_group_run')
    if not isinstance(run, dict):
        return None
    conclusion = run.get('conclusion')
    if (
        run.get('found') is True
        and run.get('status') == _RUN_STATUS_COMPLETED
        and isinstance(conclusion, str)
        and conclusion != _RUN_CONCLUSION_SUCCESS
    ):
        run_id: int | str | None = run.get('run_id')
        return run_id
    return None


def _classify_queue_settle(data: dict, stale_run_id: int | str | None = None) -> str | None:
    """Return the settle an observation establishes, or ``None`` while the PR is still in flight.

    - ``merged`` / ``closed`` — the PR's own state.
    - ``dequeued`` — the PR is open, ``in_queue`` is exactly ``False``,
      ``auto_merge_armed`` is exactly ``False``, and its newest merge-group run
      was found, completed, and concluded with anything but success. Every term
      is an identity test against the measured value, so an
      :data:`QUEUE_READ_INDETERMINATE` read on any of them yields ``None`` and
      never ``dequeued``.

    An open PR that is neither queued nor armed but has no failed merge-group run
    is NOT settled: that is also what a PR looks like in the instant between an
    enqueue call and its admission.

    ``stale_run_id`` names a failed run that belongs to an EARLIER queue attempt.
    The newest run stays that old one until the current attempt produces its
    own, so a caller that knows the id passes it and the ``dequeued`` arm then
    additionally requires the observed run to be a different one. With the
    default ``None`` no run is excluded, which is the classification a single
    read without any earlier observation makes.
    """
    pr_state = data.get('pr_state')
    if pr_state == QUEUE_PR_STATE_MERGED:
        return QUEUE_SETTLE_MERGED
    if pr_state == QUEUE_PR_STATE_CLOSED:
        return QUEUE_SETTLE_CLOSED
    run = data.get('merge_group_run')
    if not isinstance(run, dict):
        return None
    conclusion = run.get('conclusion')
    if (
        pr_state == QUEUE_PR_STATE_OPEN
        and data.get('in_queue') is False
        and data.get('auto_merge_armed') is False
        and run.get('found') is True
        and run.get('status') == _RUN_STATUS_COMPLETED
        and isinstance(conclusion, str)
        and conclusion != _RUN_CONCLUSION_SUCCESS
        and (stale_run_id is None or run.get('run_id') != stale_run_id)
    ):
        return QUEUE_SETTLE_DEQUEUED
    return None


def _pr_read_failed(operation: str, pr_number: int, failure: dict) -> dict:
    """The :data:`PR_READ_FAILED` return both queue verbs share."""
    return {
        'status': 'error',
        'operation': operation,
        'error': PR_READ_FAILED,
        'pr_number': pr_number,
        'message': str(failure.get('error') or 'the PR could not be read'),
        'context': str(failure.get('context') or ''),
    }


def cmd_pr_queue_state(args: argparse.Namespace) -> dict:
    """Handle 'pr queue-state' — report a PR's merge-queue membership from one read.

    Returns ``status: success``, ``operation: pr_queue_state`` and the fields of
    :func:`_observe_pr_queue_state`. A PR that could not be read returns
    ``status: error``, ``error: pr_read_failed``. A queue or merge-group read that
    failed is NOT an error of this verb: it is reported as ``indeterminate`` on
    the field it would have filled, beside a PR state that was read.
    """
    ok, data = _observe_pr_queue_state(args.pr_number)
    if not ok:
        return _pr_read_failed('pr_queue_state', args.pr_number, data)
    return {'status': 'success', 'operation': 'pr_queue_state', 'pr_number': args.pr_number, **data}


def cmd_pr_wait_for_queue_settle(args: argparse.Namespace) -> dict:
    """Handle 'pr wait-for-queue-settle' — wait, bounded, until the PR leaves the merge queue.

    Polls :func:`_observe_pr_queue_state` through the shared ``poll_until`` until
    :func:`_classify_queue_settle` names a settle or ``--timeout`` elapses. The
    baseline is observed once before polling; a PR that cannot be read at that
    point returns ``pr_read_failed`` and nothing is polled.

    The return is ``status: success`` on every path that produced a verdict,
    including the deadline: ``settle: timeout`` holds exactly when ``timed_out``
    is true, and there is no ``status: timeout``. A PR read that fails during the
    poll ends the wait with ``pr_read_failed`` and the ``polls`` / ``duration_sec``
    reached.

    **A run that had already failed before the wait began is not this wait's
    ejection.** When the baseline's merge-group run is found, completed, and
    concluded with anything but success, it belongs to an earlier queue attempt,
    and its id is excluded from the ``dequeued`` settle for the whole wait. A
    baseline run that is still in progress, or that succeeded, is NOT excluded:
    it may be the current attempt's run, and when it later fails the wait
    reports ``dequeued``. A newer failed run reports ``dequeued`` as well.

    The consequence: a PR that was already ejected before the wait began is not
    reported ``dequeued`` by this verb — the wait runs to ``timeout``.
    ``pr queue-state`` reports that state from a single read, and
    ``plan-orchestrator/workflow/land.md`` Step 2's ejection gate reads it before
    Step 7 reaches this wait.

    The same holds for an ejection that completes between the caller's enqueue
    and this baseline read: the attempt's own failed run is then classified as
    stale. Reaching it needs the merge-group run to finish and fail inside that
    gap. The wait then reports ``timeout`` — never a false ``merged`` — and the
    land stays in flight, so the next ``land`` run's Step 2 ejection gate
    reports ``dequeued``. Excluding only an earlier attempt's run would need
    that run's id captured before the enqueue and passed in.
    """
    ok, baseline = _observe_pr_queue_state(args.pr_number)
    if not ok:
        return _pr_read_failed('pr_wait_for_queue_settle', args.pr_number, baseline)

    stale_run_id = _failed_run_id(baseline)

    def check_fn() -> tuple[bool, dict]:
        return _observe_pr_queue_state(args.pr_number)

    def is_complete_fn(data: dict) -> bool:
        return _classify_queue_settle(data, stale_run_id) is not None

    poll_result = github_ops.poll_until(check_fn, is_complete_fn, timeout=args.timeout, interval=args.interval)

    polls = poll_result.get('polls', 0)
    duration_sec = poll_result.get('duration_sec', 0)
    if poll_result.get('error'):
        failed = _pr_read_failed(
            'pr_wait_for_queue_settle',
            args.pr_number,
            {'error': poll_result['error'], 'context': (poll_result.get('last_data') or {}).get('context', '')},
        )
        failed['polls'] = polls
        failed['duration_sec'] = duration_sec
        return failed

    final = poll_result.get('last_data') or baseline
    timed_out = bool(poll_result.get('timed_out'))
    settle = QUEUE_SETTLE_TIMEOUT if timed_out else _classify_queue_settle(final, stale_run_id)
    if settle is None:
        # poll_until returned without a deadline and without a settled
        # observation. Reporting a settle here would invent one.
        return make_error(
            'pr_wait_for_queue_settle',
            f'Queue-settle poll for PR {args.pr_number} ended without a deadline and without a settled observation',
            str(final.get('observation') or ''),
        )
    return {
        'status': 'success',
        'operation': 'pr_wait_for_queue_settle',
        'pr_number': args.pr_number,
        'timed_out': timed_out,
        'duration_sec': duration_sec,
        'polls': polls,
        'settle': settle,
        'baseline': baseline,
        'final': final,
    }


# Stable fallback label color (GitHub's own default gray) applied when the
# caller omits --color. Without a stable default, `gh label create --force`
# passes no --color at all, and `gh`'s own provider default is not guaranteed
# to match a color a prior `ensure` call (or a manually-created label) already
# set — so a bare re-run of `ensure` is not a true no-op on color. Pinning a
# stable value here (rather than relying on `gh`'s default) keeps `ensure`
# idempotent on every field, not just presence.
_DEFAULT_LABEL_COLOR = 'ededed'


def cmd_repo_label_ensure(args: argparse.Namespace) -> dict:
    """Handle 'repo label ensure' — ensure a repository label exists (idempotent).

    Uses ``gh label create {name} --force``: ``--force`` makes the create
    UPDATE an existing label in place instead of erroring, so a re-run against an
    already-present label is a no-op success (create-if-missing semantics).
    ``--color`` always has a value — an explicitly supplied color is preserved,
    otherwise the stable ``_DEFAULT_LABEL_COLOR`` fallback is sent so a color-less
    re-run cannot reset an existing label's color to whatever `gh` defaults to.
    Optional ``--description`` is passed through when supplied.
    """
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('repo_label_ensure', err)

    color = getattr(args, 'color', None) or _DEFAULT_LABEL_COLOR
    gh_args = ['label', 'create', args.label, '--force', '--color', color]
    if getattr(args, 'description', None):
        gh_args.extend(['--description', args.description])

    returncode, _stdout, stderr = github_ops.run_gh(gh_args)
    if returncode != 0:
        return make_error('repo_label_ensure', f'Failed to ensure label {args.label!r}', stderr.strip())

    return {
        'status': 'success',
        'operation': 'repo_label_ensure',
        'provider': 'github',
        'label': args.label,
        'ensured': True,
    }


def cmd_pr_update_branch(args: argparse.Namespace) -> dict:
    """Handle 'pr update-branch' subcommand - update PR branch with base branch changes."""
    is_auth, err = github_ops.check_auth()
    if not is_auth:
        return make_error('pr_update_branch', err)

    identifier, err_dict = github_ops._resolve_pr_identifier(args, 'pr_update_branch')
    if err_dict:
        return err_dict
    assert identifier is not None  # narrowing after err_dict guard

    gh_args = ['pr', 'update-branch', identifier]

    returncode, stdout, stderr = github_ops.run_gh(gh_args)
    if returncode != 0:
        return make_error('pr_update_branch', f'Failed to update branch for PR {identifier}', stderr.strip())

    return {
        'status': 'success',
        'operation': 'pr_update_branch',
        'pr_number': args.pr_number if args.pr_number else identifier,
    }


cmd_pr_close = make_pr_number_handler(
    'pr_close',
    lambda args: ['pr', 'close', str(args.pr_number)],
    github_ops.run_gh,
    github_ops.check_auth,
)


cmd_pr_ready = make_pr_number_handler(
    'pr_ready',
    lambda args: ['pr', 'ready', str(args.pr_number)],
    github_ops.run_gh,
    github_ops.check_auth,
)


def cmd_pr_edit(args: argparse.Namespace) -> dict:
    """Handle 'pr edit' subcommand - edit PR title and/or body.

    Body is consumed from the prepared scratch file for
    ``BODY_KIND_PR_EDIT``; callers who want to update only the title can skip
    preparing a body and the edit proceeds without touching the description.
    """
    # Body is optional on edit: the caller may just want to rename the PR.
    body, err_dict = read_and_consume_body(
        args.plan_id,
        BODY_KIND_PR_EDIT,
        getattr(args, 'slot', None),
        required=False,
    )
    if err_dict:
        return make_error('pr_edit', err_dict.get('message', 'body not prepared'))

    if not args.title and not body:
        return make_error(
            'pr_edit',
            'At least one of --title or a prepared body must be provided',
        )

    gh_args = ['pr', 'edit', str(args.pr_number)]
    if args.title:
        gh_args.extend(['--title', args.title])
    if body:
        gh_args.extend(['--body', body])

    result: dict = make_pr_number_handler('pr_edit', lambda a: gh_args, github_ops.run_gh, github_ops.check_auth)(args)
    if body and result.get('status') == 'success':
        delete_consumed_body(args.plan_id, BODY_KIND_PR_EDIT, getattr(args, 'slot', None))
    return result


def post_pr_comment(pr_number: int | str, body: str) -> dict:
    """Post a comment on a PR via ``gh pr comment``.

    Used by the re-review strategy registry to post a bot review-trigger
    comment (e.g. ``/review``). Reuses the existing ``run_gh`` wrapper —
    no new HTTP path. Returns a structured envelope with ``status`` of
    ``success`` or ``error``.
    """

    returncode, stdout, stderr = github_ops.run_gh(['pr', 'comment', str(pr_number), '--body', body])
    if returncode != 0:
        return make_error('post_pr_comment', 'Failed to post comment', stderr.strip())
    return {
        'status': 'success',
        'operation': 'post_pr_comment',
        'pr_number': pr_number,
        'output': stdout.strip(),
    }


def fetch_pr_reviews_with_commits(pr_number: int | str) -> dict:
    """Fetch a PR's reviews with their reviewed commit SHA and submission time.

    ``gh pr view --json reviews`` does not expose each review's reviewed commit,
    so the re-review registry needs the raw ``commit.oid`` plus ``submittedAt``
    and the author login to match a fresh review against the current HEAD. Uses
    the ``gh api`` REST path (still via ``run_gh``) — the GraphQL
    ``PullRequestReview`` node exposes ``commit`` only on a recent schema, while
    the REST ``/reviews`` payload carries ``commit_id`` directly.

    Returns a structured envelope. On success ``reviews`` is a list of
    ``{user, state, submitted_at, commit_sha, body}`` dicts. ``body`` is carried
    because a bot can submit a REVIEW object whose body is a refusal notice
    ("I could not review this") rather than feedback; the re-review wait must be
    able to classify that body and decline to count it as a completed review,
    which it cannot do from the SHA and timestamp alone.
    """

    owner, repo = github_ops.get_repo_info()
    if not owner or not repo:
        return make_error('fetch_pr_reviews_with_commits', 'Could not determine repository owner/name')

    endpoint = f'repos/{owner}/{repo}/pulls/{pr_number}/reviews'
    returncode, stdout, stderr = github_ops.run_gh(['api', endpoint, '--paginate', '--slurp'])
    if returncode != 0:
        return make_error(
            'fetch_pr_reviews_with_commits', f'Failed to fetch reviews for PR {pr_number}', stderr.strip()
        )

    try:
        raw_pages = json.loads(stdout)
    except json.JSONDecodeError:
        return make_error('fetch_pr_reviews_with_commits', 'Failed to parse gh api output', stdout[:100])

    if not isinstance(raw_pages, list):
        return make_error('fetch_pr_reviews_with_commits', 'Unexpected reviews payload shape', str(raw_pages)[:100])

    # --slurp wraps all pages into an outer array; flatten pages into a single list.
    raw_reviews: list[dict] = []
    for page in raw_pages:
        if isinstance(page, list):
            raw_reviews.extend(r for r in page if isinstance(r, dict))
        elif isinstance(page, dict):
            raw_reviews.append(page)

    reviews = [
        {
            'user': (r.get('user') or {}).get('login', 'unknown'),
            'state': r.get('state', 'UNKNOWN'),
            'submitted_at': r.get('submitted_at') or '',
            'commit_sha': r.get('commit_id') or '',
            'body': r.get('body') or '',
        }
        for r in raw_reviews
    ]
    return {
        'status': 'success',
        'operation': 'fetch_pr_reviews_with_commits',
        'pr_number': pr_number,
        'review_count': len(reviews),
        'reviews': reviews,
    }


def _cmd_pr_prepare_body(args: argparse.Namespace) -> dict:
    """Allocate a scratch path for a PR body (create or edit)."""
    kind = BODY_KIND_PR_EDIT if getattr(args, 'prepare_for', 'create') == 'edit' else BODY_KIND_PR_CREATE
    return prepare_body(args.plan_id, kind, getattr(args, 'slot', None))


def _cmd_pr_prepare_comment(args: argparse.Namespace) -> dict:
    """Allocate a scratch path for a PR comment (reply or thread-reply)."""
    kind = BODY_KIND_PR_THREAD_REPLY if getattr(args, 'prepare_for', 'reply') == 'thread-reply' else BODY_KIND_PR_REPLY
    return prepare_body(args.plan_id, kind, getattr(args, 'slot', None))
