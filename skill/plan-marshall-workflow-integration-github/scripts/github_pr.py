#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
GitHub PR workflow operations - two-verb findings contract (fetch_findings + post_responses) plus a bot_completion read verb.

The findings contract is exactly TWO pure, zero-LLM verbs — no triage judgment
lives here:

- ``fetch_findings`` fetches PR review comments, applies the keyword pre-filter
  from ``standards/comment-patterns.json`` to drop obvious noise, excludes the
  batched response body ``post_responses`` itself posts (recognized by AUTHOR
  IDENTITY — the workflow's own ``gh`` login — with the start-anchored
  ``_SELF_RESPONSE_HEADING`` as the required secondary shape, counted in
  ``count_skipped_self_response``), reports a workflow-authored comment carrying
  the batch structural signature without the heading as an emitter bypass
  (``count_skipped_emitter_bypass`` plus an ``(emitter-bypass)`` Q-Gate finding),
  excludes the re-review triggers this workflow itself posted by provenance
  (workflow identity plus an exact registered trigger body, counted in
  ``count_skipped_own_trigger`` and listed in ``own_trigger_exclusions``),
  drops a reviewer bot's acknowledgment of such a trigger as noise (its registry
  ``acknowledgment_patterns``, counted in ``count_skipped_noise``),
  then files one ``pr-comment`` finding per surviving comment via ``manage-findings
  add``. The untrusted comment body is quarantined under ``raw_input.{body}``
  (never embedded raw in the top-level ``detail``); the batched ``manage-findings
  ingest`` pass promotes it to top-level only after ``validate_struct``. Because
  the self-response filter cannot be complete (a thread-bearing disposition whose
  resolve fails leaves an unresolved reply carrying no transmission shape), a
  bounded guard reports exhaustion as a ``(self-response-loop)`` Q-Gate finding
  rather than looping silently. The bound counts the CURRENT cycle's consecutive
  self-responses (``_current_cycle_self_response_count``), not the PR's lifetime
  total, so a PR that merely completed several converged triage rounds is never
  reported as looping.
- ``post_responses`` applies already-decided triage dispositions back to the
  provider, keyed by each finding's own ``hash_id`` (no positional pairing), via
  a three-way disposition that never loses a decision: a finding with no
  ``resolution_detail`` is ``skipped`` (nothing to transmit); a thread-bearing
  finding gets the thread-reply-then-resolve path; and a thread-less finding
  whose disposition has a body is transmitted in ONE batched PR-level comment
  anchored on each source ``comment_id``. Anything that had something to say but
  could not be delivered lands in ``untransmitted`` and drives ``status:
  partial``. It reads only findings the triage pass already resolved. A ``fixed``
  disposition is held, and listed in ``deferred_until_commit``, until the finding
  carries a fix commit that the provider reports on the pull request head AND the
  CI of that head has passed. With ``--send-unstamped-fixed`` a ``fixed`` finding
  that carries no fix commit is transmitted in the same pass instead; one that
  carries a fix commit is held or released by that commit and the head's CI either
  way.

Beside the findings contract sits one auxiliary provider read:

- ``bot_completion`` reports a named bot's check-run completion state
  (``{status, in_progress, completed}``) for the PR HEAD, so the
  ``automatic-review`` wait step can await a slow bot's IN_PROGRESS check to
  completion instead of racing a fixed buffer. With ``--wait-seconds`` the one
  call holds a bounded wait over that check-run, sized against the target's
  foreground window via ``harness bash-timeout-ceiling``, and adds
  ``timed_out`` and ``waited_seconds``. Pure read — files no finding.
- ``pull_request_runs`` reports whether ANY ``pull_request``-event workflow run
  exists for the PR's head branch — the PR-WIDE observable behind the
  ``not_triggered`` participation state, where nothing ever ran on account of the
  PR so no bot could have published. An existing run that concluded ``skipped``
  keeps ``not_triggered`` false (the workflow WAS triggered); only the absence of
  any such run makes it true. Pure read — files no finding, and never reads
  ``mergeable_state``.

All verbs FAIL LOUD when GitHub is not configured: a typed ``unconfigured``
status, never a silent ``done`` no-op. LLM consumers query the ledger via
``manage-findings query --type pr-comment``.

Usage:
    github_pr.py fetch-comments [--pr <number>] [--unresolved-only]
    github_pr.py fetch_findings --pr-number <N> --plan-id <P> [--required-bots [<csv>]] [--optional-bots [<csv>]]
    github_pr.py post_responses --pr-number <N> --plan-id <P> [--send-unstamped-fixed]
    github_pr.py bot_completion --pr-number <N> --bot-kind <kind> [--wait-seconds <S> [--interval-seconds <S>]]
    github_pr.py pull_request_runs --pr-number <N>
    github_pr.py --help

``fetch_findings``'s two classification list flags take an OPTIONAL value: each
may be supplied bare (the flag with no value at all), which reads as the empty
list — identical to omitting it. A caller interpolating an empty variable
therefore produces the empty-list reading rather than an argparse rejection.
Neither list admits or drops anything, so an empty list never changes what is
ingested; it only leaves every observed bot unclassified.

Subcommands:
    fetch-comments    Fetch PR review comments (raw, no filtering or storage)
    fetch_findings    Producer-side: fetch + pre-filter + file one pr-comment finding per surviving comment
    post_responses    Apply triaged dispositions (thread-reply + resolve-thread) back to the PR, keyed by hash_id
    bot_completion    Read a named bot's check-run completion state ({status, in_progress, completed}) for the PR HEAD
    pull_request_runs Read whether any pull_request-event workflow run exists for the PR (the not_triggered observable)

Examples:
    # Fetch raw comments
    github_pr.py fetch-comments --pr 123

    # Find stage (fetch, filter, file findings with quarantined raw_input)
    github_pr.py fetch_findings --pr-number 123 --plan-id EXAMPLE-PLAN

    # Respond stage (apply already-decided dispositions back to the PR)
    github_pr.py post_responses --pr-number 123 --plan-id EXAMPLE-PLAN
"""

import hashlib
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import bot_registry
import github_ops as _github
import platform_runtime
from _github_pr import (
    REFUSAL_CAUSE_SIZE,
    REFUSAL_CONDITION_NO_UNREVIEWED_COMMIT,
    REFUSAL_LAYER_ENUMERATIVE,
    REFUSAL_LAYER_REGISTRY,
    REFUSAL_LAYER_STRUCTURAL,
    RESOLVE_THREAD_MUTATION,
    THREAD_REPLY_MUTATION,
    _is_participation_evidence,
    _is_refusal_notice,
    _is_unrecognised_refusal,
    commit_tokens,
    get_viewer_login,
    is_finished_review,
    measure_diff_size,
    named_commit_currency,
    refusal_cause,
    refusal_condition,
    refusal_layers,
    refusal_size_cap,
    review_coverage_names_commit,
    review_coverage_verdict,
)
from ci_base import extract_routing_args, register_subcommands, set_default_cwd
from github_re_review import bot_kind_for_author, is_acknowledgment_comment, is_registered_trigger_comment
from toon_parser import parse_toon
from triage_helpers import (
    ErrorCode,
    compile_patterns_from_config,
    create_workflow_cli,
    load_skill_config,
    make_error,
    safe_main,
)

# Register this script's top-level subcommand tokens so that extract_routing_args
# correctly identifies the subcommand boundary when github_pr.py is the entry
# point (i.e., does not consume a subcommand-level --plan-id as a router flag).
register_subcommands({'fetch-comments', 'fetch_findings', 'post_responses', 'bot_completion', 'pull_request_runs'})

# Resolutions that are terminal triage dispositions — a pr-comment finding in one
# of these states has been decided by the triage pass and is eligible for a
# provider response. `pending` (still awaiting triage) is deliberately excluded.
_RESPONDABLE_RESOLUTIONS = frozenset({'fixed', 'suppressed', 'accepted', 'taken_into_account', 'rejected'})

# ============================================================================
# PRE-FILTER CONFIGURATION (shared defaults + per-bot additions)
# ============================================================================
#
# The producer noise pre-filter is a three-layer, data-not-code composition:
#
#   1. SHARED / DEFAULT layer — the ``ignore`` category in comment-patterns.json.
#      These are bot-agnostic WHOLE-COMMENT acknowledgments (lgtm, approved, a
#      bare bot-handle line, …). They are matched against the commenter's OWN bare
#      prose only — fenced code blocks, blockquoted lines and ``<details>`` blocks
#      are removed first (``_own_prose``) — and a comment is noise only when that
#      prose is non-empty, no longer than ``thresholds.acknowledgment_max_length``,
#      and a pattern covers the WHOLE of it (``_is_whole_comment_acknowledgment``).
#      A phrase quoted inside a block, or sitting inside a larger comment, never
#      makes the comment an acknowledgment. comment-patterns.json used to carry the LLM decision
#      authority (full keyword classification); the producer-side migration moved
#      that to the LLM consumer, so this file now holds only the shared noise
#      baseline. Its ``code_change`` / ``explain`` categories are retained as
#      historical documentation and are NOT consulted by this script.
#
#   2. PER-BOT layer — each enabled bot's ``footer_patterns`` (branding / feedback
#      lines, stripped before the signal test) and ``ignore_patterns`` from the
#      registry (``automatic-review/standards/{bot_kind}.md``). The ignore entries
#      are literal whole-comment markers (a no-op review line, a learnings notice, …)
#      that only apply to that bot's own comments. The drop is vetoed by the same
#      bot's ``actionable_content_markers`` and by a declared concern section whose
#      text carries no declared clean verdict, so a clean-review verdict that
#      co-occurs with a finding keeps it. They are
#      sourced from the registry at runtime, so adding/adjusting a bot's noise
#      drops is a pure standards-doc edit — no change here.
#
#   3. CONTENTLESS BOILERPLATE layer — each bot's ``contentless_review_markers``
#      and ``actionable_content_markers`` from the same registry. Unlike layer 2
#      this one is CONDITIONAL on the whole body: it drops a comment only when
#      EVERY ``contentless_review_markers`` entry is present, ANY ONE declared
#      ``contentless_review_headings`` entry is present, no
#      ``actionable_content_markers`` entry is, AND every declared
#      ``concern_section_headings`` section carries a ``clean_section_verdicts``
#      literal. It exists for a bot whose review
#      comments each carry both their findings and their clean-result assertions,
#      so no unconditional whole-body marker can express "this review found
#      nothing" without also dropping the reviews that found something. Empty
#      ``contentless_review_markers`` is the fail-closed default and the state
#      every bot that has not opted in is in.
#
# A surviving comment (matched by none of the three layers) becomes a
# ``pr-comment`` finding.

PATTERNS: dict[str, Any] = load_skill_config(__file__, 'comment-patterns.json')

# The only text an acknowledgment may carry after its opening courtesy word: further
# courtesy (``thanks``, ``nothing further from me``, ``+1``, …) and punctuation. Data,
# not code — defined once in comment-patterns.json and appended to every ``ignore``
# entry, so no entry can admit arbitrary content after its opener.
_COURTESY_TAIL: str = str(PATTERNS['acknowledgment_courtesy_tail'])

# Compile the SHARED ``ignore`` regexes — the bot-agnostic default layer — each as
# its opener followed by the courtesy tail. The per-bot layer is resolved separately
# at match time from the registry (literal substring markers, not regexes), so a
# bot-specific marker only ever drops that bot's comments.
_COMPILED_IGNORE: list[re.Pattern] = []
for _priority, _pattern_list in PATTERNS.get('ignore', {}).items():
    _COMPILED_IGNORE.extend(
        compile_patterns_from_config(
            [f'(?:{opener}){_COURTESY_TAIL}' for opener in _pattern_list],
            f'comment-patterns.json [ignore][{_priority}]',
        )
    )

# The OUTER guard of the shared layer: a commenter's own prose longer than this is
# never an acknowledgment, whatever pattern it opens with. Data, not code — the
# value and its derivation are recorded in comment-patterns.json.
_ACKNOWLEDGMENT_MAX_LENGTH: int = int(PATTERNS['thresholds']['acknowledgment_max_length'])

# The regions of a comment body that are NOT the commenter's own bare prose. Only
# CLOSED regions are removed: an unclosed fence or ``<details>`` stays in the prose,
# which can only make a comment LESS likely to read as an acknowledgment.
_FENCED_BLOCK = re.compile(r'(`{3,}|~{3,})[\s\S]*?\1')
# Innermost ``<details>`` block (one containing no further opening tag); removed
# repeatedly so nested blocks peel from the inside out.
_INNERMOST_DETAILS_BLOCK = re.compile(r'<details\b[^>]*>(?:(?!<details\b)[\s\S])*?</details\s*>', re.IGNORECASE)
_BLOCKQUOTE_LINE = re.compile(r'^[ \t]*>.*$', re.MULTILINE)
# A closed HTML comment. CodeRabbit wraps its Merge Risk paragraph in
# ``<!-- final_review_risk_start --> … <!-- final_review_risk_end -->`` and names the
# level in another comment, so the comments are removed BEFORE a concern section is
# delimited: otherwise the block's own machine markers would truncate the very text
# the clean-verdict test must read. An UNCLOSED comment cannot be removed, so the
# section boundary is unknowable and the caller treats the body as NOT clean (fail
# closed) rather than risk reading a verdict out of text that was never a section.
_HTML_COMMENT = re.compile(r'<!--[\s\S]*?-->')
# The boundaries that end a concern section: the next markdown heading, the next
# sibling ``<details>`` block, or the close of the block the heading sits in.
_SECTION_BOUNDARY = re.compile(r'(?m)^#{1,6}[ \t]|<details\b|</details\s*>', re.IGNORECASE)


# ============================================================================
# FETCH-COMMENTS SUBCOMMAND (raw fetch, no filtering or storage)
# ============================================================================


def get_current_pr_number() -> int | None:
    """Get PR number for current branch via GitHub's view_pr_data()."""
    result = _github.view_pr_data()
    if result.get('status') != 'success':
        return None

    pr_number = result.get('pr_number')
    if pr_number is None or pr_number == 'unknown':
        return None
    try:
        return int(pr_number)
    except (ValueError, TypeError):
        return None


def fetch_comments(pr_number: int, unresolved_only: bool = False) -> dict[str, Any]:
    """Fetch review comments for a PR via GitHub's fetch_pr_comments_data().

    The wrapper forwards the unified comments list from the provider verbatim,
    preserving every field on each entry — including the ``kind`` discriminator
    (``inline``, ``review_body``, or ``issue_comment``). No field filtering is
    applied, so downstream callers see the full provider-side schema unchanged.

    The provider's coverage report travels with the comments: ``connections`` (one
    ``{connection, observed, cap, total, capped}`` record per connection) and
    ``complete``. ``complete`` is True only when the provider SAID so — a provider
    result that carries no completeness claim reads as not complete, because an
    absent claim establishes nothing about whether the population was clipped.
    """

    result = _github.fetch_pr_comments_data(pr_number, unresolved_only)

    if result.get('status') != 'success':
        return make_error(result.get('error', 'Failed to fetch PR comments'), code=ErrorCode.FETCH_FAILURE)

    # Re-key the envelope for github_pr.py's expected format. The ``comments``
    # list is passed through by reference — every entry retains ``kind`` and all
    # other fields produced by ``github_ops.fetch_pr_comments_data``.
    return {
        'pr_number': pr_number,
        'provider': result.get('provider', 'unknown'),
        'comments': result.get('comments', []),
        'total_comments': result.get('total', 0),
        'unresolved_count': result.get('unresolved', 0),
        'complete': result.get('complete') is True,
        'connections': result.get('connections') or [],
        'status': 'success',
    }


def cmd_fetch_comments(args):
    """Handle fetch-comments subcommand.

    The display path: each body is flattened to one line so every comment stays one
    row of the printed table (``github_ops.flatten_comment_bodies``).
    """
    # Determine PR number
    pr_number = args.pr
    if not pr_number:
        pr_number = get_current_pr_number()
        if not pr_number:
            return make_error('No PR found for current branch. Use --pr to specify.', code=ErrorCode.NOT_FOUND)

    return _github.flatten_comment_bodies(fetch_comments(pr_number, getattr(args, 'unresolved_only', False)))


# ============================================================================
# PRE-FILTER (Python-internal helper)
# ============================================================================


def _section_texts_after_heading(body: str, heading: str) -> list[str] | None:
    """Return every section under each occurrence of ``heading`` (``None`` = unreadable).

    HTML comments are removed first (see :data:`_HTML_COMMENT`), so a bot's own machine
    markers inside the section do not truncate it. Each section ends at the next markdown
    heading, the next ``<details>`` block, or the close of the block it sits in; a heading
    with no following boundary runs to the end of the body.

    ``None`` means an HTML comment could not be closed, so the section boundaries are
    unknowable. The caller treats that as NOT clean, the fail-closed direction: an
    unreadable section is never allowed to prove itself clean.
    """
    text = _HTML_COMMENT.sub(' ', body)
    if '<!--' in text:
        return None
    sections: list[str] = []
    start = 0
    while True:
        index = text.find(heading, start)
        if index < 0:
            break
        section_start = index + len(heading)
        boundary = _SECTION_BOUNDARY.search(text, section_start)
        end = boundary.start() if boundary else len(text)
        sections.append(text[section_start:end])
        start = end
    return sections


def _concern_sections_are_clean(body: str, bot_kind: str) -> bool:
    """True when every declared concern section carries a declared clean verdict.

    The content-aware layer's second veto, and the one that closes a free-text concern:
    a summary states its Merge Risk paragraph as prose, so no section-title marker can
    express it. For EVERY occurrence of each ``concern_section_headings`` entry present
    in ``body``, the text under that heading must contain at least one
    ``clean_section_verdicts`` entry; otherwise the body holds a concern and the
    contentless drop is vetoed.

    Fail-closed in both directions: a body with no declared concern heading and no
    unreadable comment is clean (there is no section to judge), while a body whose
    section carries no declared clean wording — or whose comments cannot be closed, making
    the boundaries unreadable — is NOT clean. An empty
    ``clean_section_verdicts`` therefore files every block under a declared heading until
    the clean wording is declared.
    """
    headings = [h.strip() for h in bot_registry.concern_section_headings(bot_kind) if h.strip()]
    if not headings:
        return True
    verdicts = [v.strip() for v in bot_registry.clean_section_verdicts(bot_kind) if v.strip()]
    for heading in headings:
        sections = _section_texts_after_heading(body, heading)
        if sections is None:
            return False
        for section in sections:
            if not any(verdict in section for verdict in verdicts):
                return False
    return True


def _is_contentless_boilerplate(body: str, bot_kind: str | None) -> bool:
    """True if ``body`` is ``bot_kind``'s review boilerplate carrying no content.

    The predicate is a CONJUNCTION over the bot's registry
    ``contentless_review_markers`` vetoed by ANY ``actionable_content_markers``
    entry: every required marker must be present in the body, and no
    disqualifying marker may be. When the bot declares
    ``contentless_review_headings``, the body must ALSO carry any one of them —
    the alternation that lets one clean shape be recognised under each of the
    bot's persistent review comments. All three lists are literal substrings, stripped
    before matching so an incidentally-indented registry value still matches the
    raw body (the project's normalize-both-sides-of-a-registry-comparison rule).

    A second veto covers a concern stated as PROSE under a declared
    ``concern_section_headings`` entry — the free-text shape no section-title marker
    can express — through :func:`_concern_sections_are_clean`.

    An empty ``contentless_review_markers`` short-circuits to ``False`` — the
    fail-closed default, and the state every bot that has not declared a clean
    shape is in. The conjunction is what keeps the drop safe: a body that
    deviates from the declared clean shape in ANY way (a missing marker, a
    changed marker, one actionable marker present) is left in place, so the
    predicate can only ever fail open.
    """
    kind = bot_kind or ''
    required = [m.strip() for m in bot_registry.contentless_review_markers(kind) if m.strip()]
    if not required:
        return False
    if not all(marker in body for marker in required):
        return False
    # The heading ALTERNATION: a bot publishing one clean shape under several
    # persistent review states of the SAME comment (CodeRabbit's finished walkthrough
    # and its in-progress notice) names each heading here, and the body must carry ANY
    # ONE of them. An empty list
    # adds no condition, so the conjunction above stays the whole test for every
    # bot that has not declared the field.
    headings = [h.strip() for h in bot_registry.contentless_review_headings(kind) if h.strip()]
    if headings and not any(heading in body for heading in headings):
        return False
    disqualifying = [m.strip() for m in bot_registry.actionable_content_markers(kind) if m.strip()]
    if any(marker in body for marker in disqualifying):
        return False
    return _concern_sections_are_clean(body, kind)


def _own_prose(body: str) -> str:
    """Return the commenter's own bare prose: ``body`` minus every quoted or collapsed region.

    Removed, in order: closed fenced code blocks, closed ``<details>`` blocks
    (innermost first, so nesting peels cleanly — a CodeRabbit AI-agent prompt block
    is one), and blockquoted lines. What remains is whitespace-collapsed and
    lower-cased, the form the shared ``ignore`` patterns are written against. Text
    inside any removed region is someone else's words, a machine prompt, or code —
    never the commenter acknowledging the change.
    """
    text = _FENCED_BLOCK.sub(' ', body)
    previous = None
    while previous != text:
        previous = text
        text = _INNERMOST_DETAILS_BLOCK.sub(' ', text)
    text = _BLOCKQUOTE_LINE.sub(' ', text)
    return ' '.join(text.split()).lower()


def _is_whole_comment_acknowledgment(body: str) -> bool:
    """True when the commenter's own prose IS an acknowledgment, as a whole.

    Two guards, both required (the derivation of each is recorded in
    comment-patterns.json ``_note``):

    - **Coverage** — an ``ignore`` pattern must match the WHOLE of the prose
      (``fullmatch``), never a substring of it. Each pattern is an opening
      acknowledgment followed only by ``_COURTESY_TAIL`` — further courtesy and
      punctuation — so the prose after the opener must itself be courtesy:
      ``LGTM, nothing further from me.`` is an acknowledgment, while
      ``Noted. This will crash on empty input.`` is a finding that merely opens
      politely. A phrase inside a larger comment, or one quoted in a block (already
      removed by :func:`_own_prose`), cannot make the comment an acknowledgment.
    - **Length** — the prose must be no longer than
      ``_ACKNOWLEDGMENT_MAX_LENGTH``, a second bound on how much a comment may say
      and still be dropped as a courtesy.

    Prose that is EMPTY after the regions are removed is never an acknowledgment: a
    comment consisting only of a quote or a collapsed block said nothing of its own,
    and dropping it would discard whatever the block carries.
    """
    prose = _own_prose(body)
    if not prose or len(prose) > _ACKNOWLEDGMENT_MAX_LENGTH:
        return False
    return any(p.fullmatch(prose) for p in _COMPILED_IGNORE)


def _strip_footer_markers(body: str, bot_kind: str | None) -> str:
    """Remove ``bot_kind``'s declared FOOTER block from ``body`` before the signal test.

    A footer marker is a branding / feedback-prompt line a bot appends to a SUCCESSFUL
    review, never a section that replaces it. The footer is a BLOCK, not a line: the
    marker line carries the start of the prose and several further lines follow it (a
    sponsorship sentence, the feedback prompt), so stripping only the marker LINE left
    the rest behind as if it were review signal. Everything from the first marker line
    to the end of the body is removed — a footer is terminal — which handles a footer
    spread over one line or several and leaves a body that is nothing but footer empty.

    That is what keeps a review body carrying real findings AND the footer from being
    dropped wholesale, while a body that is nothing but footer still reduces to nothing
    and is dropped as noise. A bot declaring no footer markers gets its body back
    unchanged, so every other bot's filtering is exactly as it was.
    """
    if not bot_kind:
        return body
    markers = bot_registry.footer_patterns(bot_kind)
    if not markers:
        return body
    lines = body.splitlines()
    for index, line in enumerate(lines):
        if any(marker in line for marker in markers):
            return '\n'.join(lines[:index])
    return body


def _is_obvious_noise(body: str, bot_kind: str | None = None) -> bool:
    """Pre-filter: True if the comment body is shared or per-bot noise.

    Three layers (see PRE-FILTER CONFIGURATION above):

    1. SHARED — the bot-agnostic whole-comment ``ignore`` patterns (lgtm,
       approved, a bare bot-handle line, …), applied by
       :func:`_is_whole_comment_acknowledgment` to the commenter's own bare prose
       only, and only when a pattern covers the whole of it within the length bound.
    2. PER-BOT — when ``bot_kind`` is a known reviewer bot, that bot's registry
       ``footer_patterns`` are stripped first (whole LINES removed: branding or a
       feedback prompt never decides a drop by itself), then its ``ignore_patterns``
       (literal whole-comment markers) are matched as case-sensitive substrings
       against the remaining body. These markers are exact fragments the bot emits
       on a *successful* review (a no-op review line, a learnings notice), so only
       that bot's own comments are dropped. The same bot's
       ``actionable_content_markers`` VETO that drop: a clean-review verdict that
       co-occurs with a nitpick/concern section keeps its findings.
    3. CONTENTLESS BOILERPLATE — ``_is_contentless_boilerplate``: that same bot's
       registry ``contentless_review_markers`` (ALL required) plus any one declared
       ``contentless_review_headings`` entry, vetoed by any
       ``actionable_content_markers`` entry and by a declared concern section whose
       text carries no declared ``clean_section_verdicts`` wording. Layer 2 cannot
       express this case: for
       a bot whose review comment carries both its findings and its clean-result
       assertions, an unconditional whole-body marker would drop the reviews that
       found something too.

    A layer-3 drop is counted in ``count_skipped_noise`` and given NO counter of
    its own, because it is routine successful-review boilerplate — the same class
    ``ignore_patterns`` already serves, differing only in being conditional on the
    whole body. That is unlike a REFUSAL (positive evidence the bot declined; its
    own ``count_skipped_refusal``) and unlike a SELF-RESPONSE (pipeline-authored
    re-ingestion; its own ``count_skipped_self_response``), both of which answer
    questions the noise count must not absorb.

    One further class is folded in ahead of the three layers, reusing an existing
    data source rather than new patterns:

    - REGISTERED TRIGGER — a comment whose whitespace-stripped body EQUALS a
      registered bot re-review trigger (``github_re_review.is_registered_trigger_comment``,
      derived from ``bot_registry``) is a re-review request, not reviewer feedback.
      A trigger THIS workflow posted never reaches this predicate: it is excluded
      by provenance at the earlier own-trigger stage of ``cmd_fetch_findings``
      (:func:`_is_own_trigger_comment`), counted in ``count_skipped_own_trigger``
      and reported per comment. What remains here is an exact-trigger body from any
      OTHER author, or from the workflow account when its identity could not be
      read — both keep this noise disposition.
    - ACKNOWLEDGMENT — a reviewer bot's reply that only confirms a command was
      received (``github_re_review.is_acknowledgment_comment``, derived from that
      bot's registry ``acknowledgment_patterns``). It is the counterpart of the
      trigger above — the trigger asks for a review, the acknowledgment confirms
      the ask arrived — and like it carries no review feedback, so it is dropped
      here and counted in ``count_skipped_noise``. Reviewer-bot-scoped: only the
      bot that declared the literal can acknowledge with it.

    **A REFUSAL IS NOT NOISE AND NO ARM OF THE REFUSAL-RECOGNITION STACK IS
    CONSULTED HERE.** None of the arms named in ``_github_pr.REFUSAL_LAYERS`` runs
    inside this predicate — not the registry ``refusal_patterns`` arm, not the
    structural ``_github_pr._is_rate_limit_notice`` arm, and not the enumerative
    ``_github_pr._is_unrecognised_refusal`` arm. A refusal is positive evidence that
    a bot DECLINED to review, so it is classified by ``cmd_fetch_findings`` — the
    arms answerable before this filter run ahead of it via
    ``_github_pr._is_refusal_notice``, and the enumerative arm runs immediately
    AFTER it — and surfaced in ``refused_bots[]`` / ``unrecognised_refusal[]``. The
    completeness / quorum layer must SEE the refusal, not infer absence from
    silence. Folding ``refusal_patterns`` into this drop set collapsed exactly the
    distinction the two-field split was created for, and let a PR whose every
    required reviewer refused report a clean, complete review. ``ignore_patterns``
    and the contentless-marker pair belong here; no refusal-recognition arm does.

    The enumerative arm's position is the reason it is not folded in above rather
    than an accident of ordering: it must see a body this predicate has ALREADY
    declined, because a bot's own declared clean-review text would otherwise satisfy
    it.

    Used by ``fetch_findings`` to drop obvious automated/acknowledgment noise
    before each surviving comment is persisted as a ``pr-comment`` finding. This
    is intentionally permissive — the goal is only to skip the most obvious
    noise, not to make the final classification decision (that belongs to the LLM
    consumer). Human comments (``bot_kind is None``) are checked against the
    shared layer and the registered-trigger recognizer; the per-bot
    literal-marker layers stay reviewer-bot-scoped.
    """
    if not body:
        return True
    # Pipeline-authored re-review trigger comment (exact stripped-body match).
    if is_registered_trigger_comment(body):
        return True
    if _is_whole_comment_acknowledgment(body):
        return True
    if bot_kind:
        # The bot's own confirmation that a command was received — the reply to the
        # trigger above, never review feedback.
        if is_acknowledgment_comment(body, bot_kind):
            return True
        # Footer markers are stripped BEFORE the signal test: a footer line on an
        # otherwise substantive review is branding, not a reason to discard the
        # review, while a body left with nothing but footer is still noise.
        signal = _strip_footer_markers(body, bot_kind)
        if not signal.strip():
            return True
        if any(marker in signal for marker in bot_registry.ignore_patterns(bot_kind)):
            # The same bot's actionable-content markers and a declared concern section
            # VETO the whole-comment ignore drop: a clean-review verdict that co-occurs
            # with a nitpick/concern section, or with a Merge Risk paragraph that states
            # a concern, must keep that finding. The verdict cannot veto itself — the
            # marker vocabulary is case-sensitive and the verdict reads "No actionable
            # comments", not "Actionable comments".
            actionables = [m.strip() for m in bot_registry.actionable_content_markers(bot_kind) if m.strip()]
            if not any(marker in signal for marker in actionables) and _concern_sections_are_clean(signal, bot_kind):
                return True
        return _is_contentless_boilerplate(signal, bot_kind)
    return False


# The exact heading ``_build_batched_response_body`` emits as the literal first
# line of the batched PR-level comment ``post_responses`` posts for thread-less
# dispositions. The emitter and the ``_is_self_authored_response`` recognizer BOTH
# read this one constant, so the transmission shape and the shape that recognizes
# it cannot drift apart — a renamed heading would otherwise silently reopen the
# re-ingestion loop while every test still passed.
_SELF_RESPONSE_HEADING = '## Triage dispositions'

# The STRUCTURAL SIGNATURE of the batched comment: the prefix of the per-disposition
# section heading ``_build_batched_response_body`` renders for every entry
# (``### In reply to comment_id: `<id>```). Hoisted into one constant for the same
# no-drift reason as the heading above — the emitter renders it and
# ``_is_emitter_bypass`` recognizes it, so the two cannot disagree. It is a
# SUBSTRING test, not a line-anchored one.
_BATCHED_SECTION_PREFIX = '### In reply to comment_id:'

# How many CONSECUTIVE self-authored responses — responses belonging to the
# CURRENT, still-unconverged respond → re-fetch cycle — a single fetch may observe
# before the producer reports the loop as exhausted. Mirrors
# ``phase-6-finalize.max_iterations`` (3): three unbroken turns of respond →
# re-fetch without the comment set converging is not a slow convergence, it is a
# cycle. The guard is load-bearing beyond the filter because the filter cannot be
# complete — a thread-bearing disposition whose ``resolve_thread`` failed leaves
# an unresolved reply whose body is arbitrary ``resolution_detail`` text carrying
# no transmission shape at all, so only a bound can terminate it.
#
# The comparand is ``_current_cycle_self_response_count`` — the TRAILING run of
# self-responses — NOT the cumulative ``count_skipped_self_response`` over the
# PR's whole history. ``cmd_fetch_findings`` fetches with
# ``unresolved_only=False``, so the cumulative count spans every triage cycle the
# PR ever completed; comparing it against this bound made any PR that legitimately
# converged three times report a loop that was not running.
_SELF_RESPONSE_LOOP_BOUND = 3


def _normalized_login(login: str | None) -> str:
    """Return ``login`` in the form two GitHub logins are compared in.

    GitHub logins are case-insensitive, and an App identity is reported with a
    ``[bot]`` suffix on one read path and without it on another, so both sides are
    lower-cased and stripped of that suffix before comparison.
    """
    text = str(login or '').strip().lower()
    return text.removesuffix('[bot]')


def _same_login(author: str | None, workflow_login: str | None) -> bool:
    """True when ``author`` is the workflow's own identity ``workflow_login``."""
    if not workflow_login:
        return False
    return _normalized_login(author) == _normalized_login(workflow_login)


def _opens_with_response_heading(body: str) -> bool:
    """True when ``body`` OPENS with the batched-response heading (start-anchored)."""
    return body.lstrip().startswith(_SELF_RESPONSE_HEADING)


def _is_self_authored_response(body: str, author: str | None, workflow_login: str | None) -> bool:
    """Pre-filter: True if the comment is the batched response ``post_responses`` posted.

    **Author identity is the PRIMARY key; the start-anchored heading is a REQUIRED
    secondary shape.** ``post_responses`` transmits thread-less dispositions as a
    NEW PR-level comment authored by the account ``gh`` is authenticated as — the
    same account ``_github_pr.get_viewer_login`` resolves, passed here as
    ``workflow_login``. Every other pre-filter stage misses that comment: it is
    unresolved, it is not a refusal, no ``ignore`` regex matches it, and the
    dedup cannot fire because each turn posts a comment with a NEW id. Without
    this stage the barrier re-ingests our own reply as a fresh unaddressed finding
    on every pass.

    The trade, stated because both halves are load-bearing:

    - **Identity alone is not enough.** The repo-owner account is both this
      workflow's emitter AND a genuine reviewer, so keying on the author alone
      would swallow the operator's own review comments. A workflow-authored
      comment that carries no transmission shape is therefore still filed.
    - **The heading alone is not enough.** A heading-only test drops another
      author's comment that happens to open with the heading and cannot see a
      workflow-authored comment that lost it. Another author's comment that opens
      with, or quotes, the heading is therefore still filed; a workflow-authored
      comment that lost the heading but kept the batch structure is reported by
      :func:`_is_emitter_bypass` instead of being filed as review feedback.

    The start anchor keeps its false-positive role: a blockquote (``> ## Triage
    dispositions``) or preceding prose leaves the body unmatched.

    **An unresolved identity** (``workflow_login`` is ``None`` — the viewer read
    failed) falls back to the heading-only test, the behaviour before identity
    keying. The caller DISCLOSES that fallback as ``workflow_identity:
    unresolved`` in the fetch result; it is never silently treated as resolved.

    This is deliberately NOT added to ``comment-patterns.json``: that file is the
    shared *acknowledgment-noise* layer, and a self-authored response is not noise
    — it is our own output. It gets its own counter
    (``count_skipped_self_response``), following the ``count_skipped_refusal``
    precedent.
    """
    if workflow_login is None:
        return _opens_with_response_heading(body)
    return _same_login(author, workflow_login) and _opens_with_response_heading(body)


def _is_emitter_bypass(body: str, author: str | None, workflow_login: str | None) -> bool:
    """True when a workflow-authored comment carries the batch signature WITHOUT the heading.

    The batched comment ``_build_batched_response_body`` renders carries two shapes:
    the opening ``_SELF_RESPONSE_HEADING`` and one ``_BATCHED_SECTION_PREFIX``
    section per disposition. A comment authored by the workflow identity that
    carries the section signature but does NOT open with the heading was composed
    outside the emitter — an agent bypassing ``post_responses`` — so the
    heading-keyed recognizer cannot see it. Re-keying on identity must not lose
    that detection: such a comment files no ``pr-comment`` finding (it is our own
    output, never review feedback), is counted in ``count_skipped_emitter_bypass``,
    and is REPORTED as an ``(emitter-bypass)`` Q-Gate finding rather than dropped
    silently.

    Never fires under an unresolved identity: without a resolved login there is no
    author to key on, and the heading-only fallback applies instead.
    """
    if not _same_login(author, workflow_login):
        return False
    return not _opens_with_response_heading(body) and _BATCHED_SECTION_PREFIX in body


def _is_own_trigger_comment(body: str, author: str | None, workflow_login: str | None) -> bool:
    """True when the comment is a re-review trigger THIS workflow posted.

    Exclusion by PROVENANCE, not by body shape: the stripped body must EQUAL a
    registered bot re-review trigger (``github_re_review.is_registered_trigger_comment``,
    derived from ``bot_registry`` — the same data source the trigger poster reads)
    AND the author must be the workflow identity, the account
    ``github_re_review._ReReviewStrategy.request_fresh_review`` posts the trigger
    under. Both halves are required:

    - An exact-trigger body from ANY other author is not ours, so it is not excluded
      here; it keeps the noise disposition :func:`_is_obvious_noise` gives it.
    - A body that merely QUOTES a trigger string is not an exact match, so it is not
      a trigger at all and is ingested like any other comment.

    Never fires under an unresolved identity: without a resolved login there is no
    author to key on, so the comment keeps the noise disposition and the fetch
    result discloses the degradation as ``workflow_identity: unresolved``.
    """
    return _same_login(author, workflow_login) and is_registered_trigger_comment(body)


def _needs_workflow_identity(body: str) -> bool:
    """True when ``body`` carries a shape only the workflow's own identity can classify.

    The stages keyed on the workflow identity — self-response, emitter bypass, and
    own trigger — decide nothing for a comment that carries no transmission shape
    (the batched-response heading or section signature) and is not a registered
    trigger; such a comment is classified the same whoever wrote it. The identity is
    therefore read only when at least one fetched comment passes this test.
    """
    return _opens_with_response_heading(body) or _BATCHED_SECTION_PREFIX in body or is_registered_trigger_comment(body)


#: ``workflow_identity`` values in the fetch result. ``not_needed`` is distinct from
#: ``unresolved``: no fetched comment carried a transmission shape or a registered
#: trigger, so no stage asked for the identity — nothing was degraded. ``unresolved``
#: means a stage needed it and the viewer read failed, so the heading-only fallback
#: ran and a workflow-authored trigger kept its noise disposition.
WORKFLOW_IDENTITY_RESOLVED = 'resolved'
WORKFLOW_IDENTITY_UNRESOLVED = 'unresolved'
WORKFLOW_IDENTITY_NOT_NEEDED = 'not_needed'


def _resolve_workflow_login(comments: list[dict]) -> tuple[str | None, str]:
    """Return ``(login, workflow_identity)`` for the comments of one fetch.

    The login is the account this workflow posts as, read at most ONCE per fetch
    through ``_github_pr.get_viewer_login`` — the account the authenticated ``gh``
    resolves to, which is the account ``_github_pr.post_pr_comment`` posts the
    batched response and the re-review triggers under. It is read only when some
    comment needs it (:func:`_needs_workflow_identity`); otherwise no stage needs it
    and ``workflow_identity`` is ``not_needed``. A failed read yields
    ``(None, 'unresolved')`` — never a guessed login.
    """
    if not any(_needs_workflow_identity(str(c.get('body') or '')) for c in comments):
        return None, WORKFLOW_IDENTITY_NOT_NEEDED
    login, _error = get_viewer_login()
    if not login:
        return None, WORKFLOW_IDENTITY_UNRESOLVED
    return login, WORKFLOW_IDENTITY_RESOLVED


def _current_cycle_self_response_count(comments: list[dict], workflow_login: str | None) -> int:
    """Count the self-responses belonging to the CURRENT, still-unconverged cycle.

    The bounded guard needs the number of unbroken respond → re-fetch turns in the
    cycle running RIGHT NOW, not the number of self-responses the PR accumulated
    over its lifetime. ``cmd_fetch_findings`` fetches with ``unresolved_only=False``,
    so a raw count spans every cycle the PR ever completed: a PR that legitimately
    converged three times carries three self-responses and would report a loop that
    is not running, filing a spurious ``(self-response-loop)`` Q-Gate finding long
    after every finding was resolved.

    The discriminator is CONSECUTIVENESS in time. A non-converging cycle posts
    self-response after self-response with nothing else in between — nobody else is
    speaking, which is precisely what "not converging" means. A converged cycle is
    always followed by fresh reviewer activity before the next cycle starts, so its
    self-responses sit BEHIND that activity. Counting only the trailing run
    therefore keeps the termination guarantee for a genuine loop while historical
    converged cycles stop counting as evidence of an active one.

    A self-response is recognized by the SAME predicate the filing pre-filter uses
    (:func:`_is_self_authored_response`, keyed on ``workflow_login``), so the guard
    and the filter can never disagree about which comments are ours.

    Two comment classes are transparent to the run — neither counts nor breaks it:

    - A **registered re-review trigger** (``is_registered_trigger_comment``) is
      pipeline-authored, exactly like the self-responses themselves. Letting it
      break the run would let the pipeline reset its own guard forever by
      interleaving trigger → response → trigger → response, masking the very loop
      class this bound exists to terminate.
    - An **emitter bypass** (:func:`_is_emitter_bypass`) is pipeline-authored too,
      for the same reason: our own output must not reset our own guard.

    Everything else — any reviewer bot comment, any human comment — breaks the run:
    somebody other than this pipeline spoke, so the next self-response opens a new
    cycle rather than continuing the old one.

    Ordering is established here and is load-bearing: ``fetch_pr_comments_data``
    emits comments GROUPED BY KIND (inline threads, then review bodies, then issue
    comments), NOT chronologically. Self-responses are posted as ``issue_comment``
    and therefore always land in the last group, so scanning the provider list
    as-received would read every historical self-response as one contiguous tail
    and reproduce the exact false positive this function removes. Sorting by
    ``created_at`` first is what makes the trailing run mean "most recent in time".
    A comment whose ``created_at`` the provider omitted sorts as oldest and so
    cannot inflate the run; the stable sort preserves provider order among ties.

    Args:
        comments: The raw provider comment records for the PR.
        workflow_login: The workflow's own login, or ``None`` when it could not be
            resolved (the heading-only fallback then applies).

    Returns:
        The number of consecutive most-recent self-authored responses.
    """
    ordered = sorted(comments, key=lambda c: str(c.get('created_at') or ''))
    count = 0
    for comment in reversed(ordered):
        body = str(comment.get('body') or '')
        author = comment.get('author')
        if _is_self_authored_response(body, author, workflow_login):
            count += 1
            continue
        if is_registered_trigger_comment(body) or _is_emitter_bypass(body, author, workflow_login):
            continue
        break
    return count


# ============================================================================
# FAIL-LOUD CONFIG GUARD (shared by fetch_findings + post_responses)
# ============================================================================


def _unconfigured_result(operation: str, detail: str) -> dict[str, Any]:
    """Build the typed ``unconfigured`` fail-loud signal (never a silent no-op).

    Both provider verbs return this shape — status ``unconfigured`` — when GitHub
    is not authenticated/reachable, so a caller can distinguish "provider not
    set up" from a genuine zero-findings success. A
    silent ``done``/``success`` on an unconfigured provider is the prohibited
    anti-pattern.
    """
    return {
        'status': 'unconfigured',
        'operation': operation,
        'provider': 'github',
        'detail': detail,
    }


# ============================================================================
# FETCH_FINDINGS SUBCOMMAND (producer-side fetch + filter + file to ledger)
# ============================================================================

# Matches the ``comment_id: <value>``, ``thread_id: <value>`` and ``kind: <value>``
# lines written into every pr-comment finding's ``detail`` block by
# cmd_fetch_findings.
#
# The value class requires a leading non-whitespace character (``\S``) and matches
# only horizontal whitespace around it (``[ \t]``), never ``\s`` (which spans
# newlines). This is load-bearing for ``thread_id``: a thread_id-less finding is
# written as the literal line ``thread_id: `` (empty value, trailing space). A
# newline-spanning ``\s*(?P<id>.+?)`` would capture the *next* detail line (or the
# trailing space) as a spurious truthy id, so ``post_responses`` would try to
# resolve a non-existent thread instead of correctly reporting the finding as
# undeliverable. The ``\S``-anchored, line-bounded value class yields no match for
# an empty value, so ``_detail_field`` returns ``''``.
_COMMENT_ID_DETAIL = re.compile(r'^comment_id:[ \t]*(?P<id>\S[^\n]*?)[ \t]*$', re.MULTILINE)
_THREAD_ID_DETAIL = re.compile(r'^thread_id:[ \t]*(?P<id>\S[^\n]*?)[ \t]*$', re.MULTILINE)
_KIND_DETAIL = re.compile(r'^kind:[ \t]*(?P<id>\S[^\n]*?)[ \t]*$', re.MULTILINE)
# The EDIT TERM — the third term of the cross-iteration filing dedup identity, stamped
# into every finding this producer stores so the key can be reconstructed from the store.
# A finding written before this term existed carries no such line and extracts ``''``,
# which is what makes a pre-upgrade row recognisable rather than merely different.
_EDIT_TERM_DETAIL = re.compile(r'^edit_term:[ \t]*(?P<id>\S[^\n]*?)[ \t]*$', re.MULTILINE)
# The originating PR, stamped by ``cmd_fetch_findings`` as the first ``detail``
# line. ``post_responses`` filters on it so a plan whose findings store spans
# several PRs transmits each disposition only to the PR it came from.
#
# Unlike the three patterns above this one is anchored to the START OF THE WHOLE
# detail string (``\A``, no ``re.MULTILINE``) and accepts a digits-only id. Both
# narrowings are deliberate: the producer writes ``pr_number`` as the FIRST detail
# line and always as an integer, so a per-line ``search`` would additionally honour
# a ``pr_number:`` line appearing anywhere later in the block — including inside
# text a future producer change might append — and a ``\S``-class value would admit
# a non-numeric id. ``cmd_post_responses`` routes on this extraction to decide
# ``belongs_to_pr_<n>`` vs ``pr_number_unrecorded``, so anything that does not match
# the producer's own shape must resolve as unrecorded rather than widen the
# routing predicate's trust surface.
_PR_NUMBER_DETAIL = re.compile(r'\Apr_number:[ \t]*(?P<id>[0-9]+)[ \t]*(?:\n|\Z)')

# The comment kinds that are GENUINELY threadless — GitHub gives them no
# resolvable review thread, so the only way to transmit their disposition is the
# batched PR-level comment. This is the ONLY admission predicate for the batch:
# ``post_responses`` routes on thread-BEARING-ness (the comment's kind), never on
# whether a ``thread_id`` happened to be extractable. An ``inline`` finding whose
# ``thread_id`` is missing is undeliverable, NOT threadless, and is reported in
# ``untransmitted`` rather than silently downgraded into the batch.
#
# The set is deliberately CLOSED rather than derived as ``PR_COMMENT_KINDS -
# {'inline'}``: a kind added to the vocabulary later must be classified by hand,
# because auto-inheriting the threadless side is exactly the silent-batching
# failure this predicate exists to prevent. An unrecognised or unrecorded kind
# therefore takes the thread-bearing path and surfaces as untransmitted.
_THREADLESS_KINDS = frozenset({'review_body', 'issue_comment'})

# How much of an unrecognised refusal's body travels on its record. The excerpt is
# not decoration — it is the REMEDY: the phrasing an operator copies into the bot's
# ``refusal_patterns`` so the next fetch reclassifies the same body through the
# registry arm. It is bounded because the record rides a TOON envelope, and a
# refusal notice states its point early, so the opening characters carry the
# phrasing worth filing.
_UNRECOGNISED_REFUSAL_EXCERPT_CHARS = 400


def _detail_field(detail: str | None, pattern: re.Pattern) -> str:
    """Extract a labelled value (``comment_id`` / ``thread_id``) from a pr-comment finding's detail block."""
    match = pattern.search(detail or '')
    return match.group('id') if match else ''


def _comment_edit_term(comment: dict) -> str:
    """Return the EDIT TERM of ``comment`` — the third term of the dedup identity.

    ``updated_at`` when the provider supplied one: a bot that edits its one persistent
    comment in place moves that value, so an edited comment presents as new information
    while an unchanged re-fetch still dedupes.

    A body digest when it did not. The fallback is required rather than cosmetic: with
    no third term at all an edited comment carrying no ``updated_at`` would collapse
    back onto the two-term key and be dropped as a duplicate — the exact defect the
    widening closes. The digest moves when the body moves, which is the same question
    ``updated_at`` answers, read from the content instead of from the metadata.

    The digest is computed over the FLATTENED body (``github_ops.flatten_comment_body``)
    — the form the provider fetch delivered before it kept line structure — so a
    comment stored under a digest key re-dedupes rather than re-filing.
    """
    updated_at = str(comment.get('updated_at') or '')
    if updated_at:
        return updated_at
    flattened = _github.flatten_comment_body(str(comment.get('body') or ''))
    digest = hashlib.sha256(flattened.encode('utf-8')).hexdigest()
    return f'sha256:{digest}'


def _read_pr_comment_findings(query_findings, plan_id: str) -> dict[str, Any]:
    """Return the plan's ``pr-comment`` query payload, or the store's own REFUSAL.

    ``manage-findings`` answers a plan whose directory is not under the root it
    resolved with ``error: findings_store_unresolved`` and NO ``findings`` key. A
    caller reading ``result.get('findings') or []`` therefore received an EMPTY LIST
    for a store nobody reached, and every verdict computed downstream from it — "no
    comment was ever filed here", "there is nothing to respond to" — was derived from
    a substrate that was never opened. Recognising the refusal first is what carries
    the store's own named error code out of this producer instead of a clean zero.

    ⛔ A store that RESOLVED and legitimately holds no ``pr-comment`` finding is
    untouched by this: it still returns the ordinary success payload with an empty
    ``findings`` list. Only an UNREACHED store refuses.

    Args:
        query_findings: The ``_findings_core.query_findings`` callable.
        plan_id: Plan identifier whose findings store is queried.

    Returns:
        The successful query payload — whose ``findings`` key the caller may then
        read — or the refusal dict (``status: error`` plus the store's provenance)
        for the caller to return verbatim.
    """
    from _findings_store_state import as_unresolved_store_error

    result = query_findings(plan_id, finding_type='pr-comment')
    refusal = as_unresolved_store_error(result)
    return refusal if refusal is not None else result


def _existing_pr_comment_keys(
    findings: list[dict],
) -> tuple[set[tuple[str, str, str]], set[tuple[str, str]]]:
    """Return the dedup keys already stored as pr-comment findings, in BOTH shapes.

    Each pr-comment finding embeds its source ``comment_id`` on a
    ``comment_id: <value>`` line inside its ``detail`` block, its ``edit_term`` on an
    ``edit_term: <value>`` line, and carries the resolved ``bot_kind`` as a top-level
    field. Reconstructing those keys from the persisted findings (across all resolution
    states) lets the producer skip any comment — thread-bearing or thread_id-less, from
    any bot kind — that was already staged in a prior finalize iteration, closing the
    cross-iteration phantom loop for all bots.

    The identity is ``(bot_kind, comment_id, edit_term)``. Keying on ``bot_kind``
    alongside the id avoids a collision between two distinct bots that happen to reuse
    the same numeric comment id; a human-authored finding (``bot_kind`` unset)
    contributes ``('', comment_id, edit_term)``. The EDIT TERM is what lets an
    in-place-edited review present as new information: without it, a bot that edits its
    one persistent comment to carry a real finding was credited as participating while
    the dedup dropped the comment, so the reviewer read present-and-clean and its actual
    feedback never became a finding.

    A PURE projection over an already-read finding list. The read itself lives in
    :func:`_read_pr_comment_findings`, so the caller settles the unreached-store
    refusal ONCE, before any key is reconstructed — this function can no longer turn
    a store it never reached into an empty key set, which would present a PR's entire
    comment history as unfiled and re-file all of it.

    Args:
        findings: The plan's stored ``pr-comment`` finding records.

    Returns:
        ``(keys, legacy_keys)`` — the three-term identities, and the two-term
        ``(bot_kind, comment_id)`` identities of findings stored BEFORE the edit term
        existed. A pre-upgrade row carries no ``edit_term`` line, so it can match no
        three-term key; it is deduped on the two-term key against ANY edit term
        instead. Without that, the upgrade would re-file a PR's entire comment history
        once, on the first fetch after it landed.
    """
    keys: set[tuple[str, str, str]] = set()
    legacy_keys: set[tuple[str, str]] = set()
    for finding in findings:
        detail = finding.get('detail')
        comment_id = _detail_field(detail, _COMMENT_ID_DETAIL)
        if not comment_id:
            continue
        bot_kind = finding.get('bot_kind') or ''
        edit_term = _detail_field(detail, _EDIT_TERM_DETAIL)
        if edit_term:
            keys.add((bot_kind, comment_id, edit_term))
        else:
            legacy_keys.add((bot_kind, comment_id))
    return keys, legacy_keys


def _stored_pr_comment_hashes(findings: list[dict]) -> dict[tuple[str, str], str]:
    """Return ``(bot_kind, comment_id) -> hash_id`` of the finding an in-place edit updates.

    The companion of :func:`_existing_pr_comment_keys` for the update path: a comment
    whose two-term identity is already stored but whose edit term is new is the same
    COMMENT carrying new INFORMATION, so its stored finding is rewritten rather than a
    second finding filed beside it. Only rows that carry an edit term are mapped — a
    pre-upgrade row dedupes on the two-term key before this map is consulted.

    When the store holds several findings for one comment — the shape an edited comment
    left behind before edits updated in place — the LAST one in store order wins: it is
    the most recently filed, so it carries the text the next edit replaces.

    A PURE projection over an already-read finding list, like its companion.
    """
    hashes: dict[tuple[str, str], str] = {}
    for finding in findings:
        detail = finding.get('detail')
        comment_id = _detail_field(detail, _COMMENT_ID_DETAIL)
        hash_id = str(finding.get('hash_id') or '')
        if not comment_id or not hash_id or not _detail_field(detail, _EDIT_TERM_DETAIL):
            continue
        hashes[(finding.get('bot_kind') or '', comment_id)] = hash_id
    return hashes


# The plan-scoped CURRENCY LEDGER: per ``participation_requires_update`` comment the
# plan has credited, the ``(bot_kind, comment_id)`` key with the merge-candidate SHA
# AND the comment's ``updated_at`` at the fetch that last credited it. It is the SOLE
# source the currency test reads, so a comment stored as a finding and a comment
# dropped as noise (a clean summary with no concern) are treated identically — the
# ledger records the credit regardless of whether the comment produced a finding.
#
# Recording BOTH the SHA and the ``updated_at`` keeps the ledger a complete record of
# each credit: the SHA is what the currency test compares against the merge candidate,
# and the timestamp is the comment's own edit stamp at the moment that credit was
# recorded — provenance, never a movement test. A comment's ``updated_at`` says the bot
# touched its comment, not which commit it reviewed.
#
# It sits BESIDE the findings store (the same ``artifacts/`` root) rather than
# inside ``artifacts/findings/``, and that placement is load-bearing: these are
# observation records, not findings. Filing them as findings — in any resolution
# state — would put routine clean-review boilerplate back in front of operator
# triage, into the pending-findings gate, and into the review-retrospective
# aggregation, which is the whole class of defect the contentless drop removes.
_CURRENCY_LEDGER_ARTIFACT = 'pr-participation-currency-ledger.jsonl'

#: The filename the ledger was written under before it was named for what it holds. It is
#: READ and never written, and that read is DATA MIGRATION rather than a deprecation
#: shim: the rows under this name are real credits, so a reader that stopped opening the
#: file would hand every comment recorded there back to the first-observation arm and
#: credit — at any resolvable HEAD — precisely the reviews the ledger was keeping honest.
#: It therefore does not expire with the rename.
_LEGACY_CURRENCY_LEDGER_ARTIFACT = 'pr-noise-dropped-comments.jsonl'


def _currency_ledger_path(plan_id: str) -> Path:
    """Resolve the plan-scoped path the currency ledger is WRITTEN to."""
    from jsonl_store import get_artifact_path

    return get_artifact_path(plan_id, _CURRENCY_LEDGER_ARTIFACT)


def _legacy_currency_ledger_path(plan_id: str) -> Path:
    """Resolve the plan-scoped path the currency ledger was written to before the rename.

    Read-only. See :data:`_LEGACY_CURRENCY_LEDGER_ARTIFACT` for why the read survives.
    """
    from jsonl_store import get_artifact_path

    return get_artifact_path(plan_id, _LEGACY_CURRENCY_LEDGER_ARTIFACT)


class _InvalidLegacyRecord:
    """A currency-ledger row present in the file but carrying no usable reviewed SHA."""

    __slots__ = ()

    def __repr__(self) -> str:  # pragma: no cover — diagnostic only
        return '<invalid legacy currency record>'


#: The STATED sentinel for a ledger row that exists but cannot anchor a credit — a row
#: written before the artifact carried a ``reviewed_commit_sha``, or one whose SHA is
#: empty. It is a THIRD state, distinct from both *no record* (``None``) and *a usable
#: record* (a ``(sha, updated_at)`` pair), and it is what makes the distinction legible.
#:
#: ⛔ Dropping such a row instead is the NON-FIX: an absent key takes the
#: first-observation arm, so a dropped row credits the bot at any resolvable advanced
#: HEAD — precisely the false credit the currency test exists to deny. The row must
#: survive the read and be REFUSED by the predicate, not vanish from it.
INVALID_LEGACY_RECORD = _InvalidLegacyRecord()

#: A ledger value: a usable ``(reviewed_commit_sha, updated_at)`` pair, or the sentinel.
#:
#: Consumers ask ``isinstance(record, _InvalidLegacyRecord)`` — a MEANING guard over the
#: stated identity above (ADR-015), never a truthiness test on the tuple's first element,
#: which is exactly the inline check that let a ``('', '')`` row fall through to the edit
#: arm and credit essentially any real comment.
CurrencyRecord = tuple[str, str] | _InvalidLegacyRecord


def _recorded_currency_records(plan_id: str) -> dict[tuple[str, str], CurrencyRecord]:
    """Return ``(bot_kind, comment_id) -> (reviewed_commit_sha, updated_at)`` for earlier credits.

    The currency ledger the currency test reads. Each entry is the ``(sha,
    updated_at)`` at which a ``participation_requires_update`` comment was LAST
    credited — the SHA is what the test compares against the merge candidate, and the
    ``updated_at`` records when that credit was observed. The timestamp is provenance,
    not a credit test: a comment's own ``updated_at`` moving is not evidence about the
    commit it reviewed. Only prior fetches contribute — the current fetch's credits are
    appended after the participation loop has read this map, so a comment observed for
    the first time still takes the first-observation arm on the run that observed it.
    Last row wins per key, so a re-credit at a new HEAD supersedes the old record.

    A missing ledger reads as the empty map (no fetch has run for this plan yet).

    BOTH filenames are read — the pre-rename one first, then the current one — because a
    plan whose ledger was written before the rename holds its credits under the old name
    and nothing ever rewrites them. The current file is read SECOND so that, key by key,
    it supersedes the older anchor under the same last-row-wins rule that governs repeat
    credits within one file; a key the current file does not carry still resolves from the
    older one. ⛔ Reading the old file only when the new one is ABSENT is the shape to
    avoid, and it is not equivalent: the writer appends only CHANGED records, so the first
    post-rename credit creates a current file holding that one key, and a per-file
    fallback would from then on drop every unchanged key back to the first-observation arm
    — crediting at any resolvable HEAD exactly the reviews the ledger was anchoring.

    A row whose ``reviewed_commit_sha`` is missing or empty maps to
    :data:`INVALID_LEGACY_RECORD` — the third state — rather than to a
    ``('', updated_at)`` pair that would read as a usable anchor and be compared against
    the merge candidate, and rather than being dropped, which would hand the
    comment to the first-observation arm and credit it at any resolvable advanced HEAD.
    """
    from jsonl_store import read_jsonl

    records: dict[tuple[str, str], CurrencyRecord] = {}
    for path in (_legacy_currency_ledger_path(plan_id), _currency_ledger_path(plan_id)):
        for record in read_jsonl(path):
            key = (str(record.get('bot_kind') or ''), str(record.get('comment_id') or ''))
            sha = str(record.get('reviewed_commit_sha') or '')
            if not sha:
                records[key] = INVALID_LEGACY_RECORD
                continue
            records[key] = (sha, str(record.get('updated_at') or ''))
    return records


def _record_currency_records(plan_id: str, records: dict[tuple[str, str], tuple[str, str]]) -> None:
    """Append currency records whose ``(sha, updated_at)`` changed since the last fetch.

    Callers pass only records that DIFFER from the current ledger value (a new key,
    or a re-credit at a new SHA), so the file accretes one row
    per distinct credit rather than one row per fetch. Sorted so the file order is
    deterministic.

    Only the CURRENT filename is ever written. The pre-rename file is read by
    :func:`_recorded_currency_records` and left untouched, so a plan's older credits keep
    resolving without this writer having to rewrite a file it did not create.
    """
    from jsonl_store import append_jsonl

    path = _currency_ledger_path(plan_id)
    for (bot_kind, comment_id), (sha, updated_at) in sorted(records.items()):
        append_jsonl(
            path,
            {
                'bot_kind': bot_kind,
                'comment_id': comment_id,
                'reviewed_commit_sha': sha,
                'updated_at': updated_at,
            },
        )


#: The ONE timestamp shape the ordering below is valid over: fixed-width ISO-8601 UTC
#: with a literal trailing ``Z``, as the GitHub API emits for both comment timestamps
#: and commit timestamps. Two strings of this shape sort lexicographically in the same
#: order as the instants they name, which is what makes a bare ``<`` a correct ordering
#: test. A string in ANY other shape — a numeric UTC offset (``+02:00``), a
#: fractional-second form, a bare date, an epoch integer — does NOT sort against this
#: one, so mixing shapes turns ``<`` into a silently wrong ordering CLAIM rather than
#: into a comparison error something would notice. The regex is therefore the
#: comparability guard, not a validation nicety.
_ISO_UTC_TIMESTAMP = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$')


def _comment_predates_commit(comment: dict, merge_candidate_committed_at: str) -> bool:
    """True when ``comment`` demonstrably existed BEFORE the merge-candidate commit.

    The comment's own latest timestamp is the LATER of ``updated_at`` / ``created_at``
    — the moment it last said anything. When that moment precedes the commit's own
    timestamp, the comment cannot be an observation of that commit, however empty the
    currency ledger is.

    Returns False whenever the question cannot be decided: an unreadable commit
    timestamp, an absent comment timestamp, or timestamps that do not compare. An
    unknown ordering is NOT a claim that the comment predates the commit, and the
    caller must not read it as one — the withholding here rests on positive evidence
    of the ordering, never on its absence.

    "Do not compare" is a GUARDED condition, not an assumed one: every timestamp that
    reaches the ``<`` must match :data:`_ISO_UTC_TIMESTAMP`, and any that does not
    sends the whole question to False. Without that guard the ordering is a bare
    lexicographic string compare, and a format mismatch — one side offset-stamped, one
    side ``Z``-stamped — yields a confident but silently wrong ordering claim instead
    of the undecided answer promised above. The comment's OWN two timestamps are
    guarded for the same reason before ``max`` picks between them: a lexicographic max
    over two differently-shaped strings does not select the later moment.
    """
    commit_at = str(merge_candidate_committed_at or '')
    if not _ISO_UTC_TIMESTAMP.match(commit_at):
        return False
    stamps = [
        stamp
        for stamp in (
            str(comment.get('updated_at') or ''),
            str(comment.get('created_at') or ''),
        )
        if stamp
    ]
    if not stamps:
        return False
    if not all(_ISO_UTC_TIMESTAMP.match(stamp) for stamp in stamps):
        return False
    return max(stamps) < commit_at


def _reviewed_at_merge_candidate(
    comment: dict,
    currency_records: dict[tuple[str, str], CurrencyRecord],
    bot_kind: str,
    merge_candidate_sha: str,
    merge_candidate_committed_at: str = '',
    *,
    allow_first_observation: bool = True,
) -> bool:
    """Return True when ``comment`` proves a review of the MERGE CANDIDATE commit.

    The currency qualifier for a bot that re-reviews by EDITING one persistent
    comment in place instead of posting a new one. Such a comment's continued
    existence proves only that the bot reviewed at SOME commit, so crediting it on
    presence alone would silently score a review of an earlier commit as a review
    of the tree being merged after a loop-back or a force-push. The credit is
    therefore anchored to the merge candidate's SHA, and the verdict is a PURE
    COMPARISON that consumes no observation state — so it is identical however many
    times it is evaluated **while the merge candidate remains resolvable**. That
    qualification is the honest reach of the claim, not a hedge: the SHA is read per
    fetch from a fallible provider call, so a resolved-then-unresolved sequence moves
    the verdict from a credit to the undecidable outcome without any observation state
    having been consumed. Idempotence holds over repeated evaluation, never over a
    changed ability to read the head. That fixes both original defects at once: the dead-anchor
    false positive AND the observer effect (the old first-presence arm was *consumed*
    on the first fetch, flipping the same unedited comment to stale on the second
    look at the same HEAD).

    ``currency_records`` maps every ``(bot_kind, comment_id)`` the plan has credited
    to the ``(reviewed_commit_sha, updated_at)`` at that LAST credit — the currency
    ledger. The credit holds when ANY of:

    - **SHA currency** — the recorded review is against the merge candidate. This is
      the idempotent arm: re-running at the same HEAD reads the same recorded SHA
      and returns the same answer, and it replaces the old observation-history term
      so no participation path reads ``observed_keys`` as a currency signal.
    - **First observation** — the comment is not yet in the ledger, so this fetch is
      observing it at the merge candidate; the caller records it. This arm is guarded
      on a resolvable (non-empty) ``merge_candidate_sha``: a failed head-SHA read
      cannot anchor the credit, so it FAILS CLOSED rather than crediting an
      observation it could not tie to a commit. Failing closed here is also what
      keeps the verdict idempotent when the head-SHA read fails — a later fetch that
      likewise cannot read the SHA reaches the same (blocking) answer, not a flip.
      It is guarded a second way when ``merge_candidate_committed_at`` is readable:
      a comment whose own timestamps PREDATE the merge-candidate commit cannot be an
      observation of it, whatever the ledger does or does not remember — the comment
      demonstrably existed before the code did. When the commit timestamp cannot be
      read the arm keeps its SHA-only behaviour, because an unreadable timestamp is
      not an ordering claim; that unresolved read is disclosed by the caller rather
      than turned into a new blocking state here.
    - **Invalid legacy record** — a row that exists but carries no usable reviewed
      SHA (:data:`INVALID_LEGACY_RECORD`) yields False outright. It is neither a
      first observation nor a usable anchor, and reading it as either is how a
      pre-upgrade row credited a bot at any advanced HEAD. The third state is
      recognised by identity, not by testing the anchor for truthiness.

    A comment last credited against an EARLIER commit yields False: stale evidence,
    which is neither absence nor participation.

    ⛔ **An EDIT is not evidence, and ``updated_at`` is never a credit test.** A moved
    ``updated_at`` says the bot touched its comment; it does not say what the comment
    now claims, so a marker-bearing summary re-worded, corrected or flipped to its own
    in-progress state cannot be scored as a review of the current commit. What PLACES a
    comment is one of: its OWN evidence naming the merge candidate (the named-commit arm
    the caller evaluates first, which covers a coverage marker, a provider-reported
    ``commit_id`` and a full id written into the body); a ledger row anchored at that
    commit (``recorded_sha == merge_candidate_sha``); or the first-observation assumption,
    available only when nothing is recorded, bounded by the comment not predating the
    commit, and withheld entirely on the refusal path (``allow_first_observation=False``,
    where an unanchored comment beside a refusal proves only that it existed). A comment
    whose evidence names no commit and whose recorded SHA is an earlier commit is STALE
    here — the honest verdict for THIS comment. Lifting a bot's stale verdict needs the
    bot's own later statement, which is a BOT-level arm applied after this predicate:
    :func:`_stale_review_covered_by_reply`.
    """
    comment_id = str(comment.get('id') or 'unknown')
    record = currency_records.get((bot_kind, comment_id))
    if isinstance(record, _InvalidLegacyRecord):
        # The third state: a row that EXISTS but anchors nothing. Refused outright —
        # falling through to the first-observation arm is what credited a pre-upgrade
        # row at any resolvable advanced HEAD.
        return False
    if record is None:
        # First observation — credit only when the merge candidate is resolvable AND
        # the comment does not predate the commit it would be credited against.
        #
        # ``allow_first_observation`` is the refusal-path bound: an unanchored comment
        # observed for the first time proves it existed, not which commit it reviewed,
        # so beside a refusal it must not be credited on observation alone — the very
        # inference a refusal is a statement against. A caller that has no refusal to
        # weigh keeps the arm.
        if not allow_first_observation:
            return False
        if not merge_candidate_sha:
            return False
        return not _comment_predates_commit(comment, merge_candidate_committed_at)
    recorded_sha = record[0]
    return bool(merge_candidate_sha) and recorded_sha == merge_candidate_sha


def _stale_review_covered_by_reply(comments: list[dict], bot_kind: str, merge_candidate_committed_at: str) -> str:
    """Return the id of ``bot_kind``'s reply that covers the merge candidate, or ``''``.

    The one arm that credits a review the currency test placed at an EARLIER commit.
    It rests on the bot's own statement: a reply whose condition is
    ``no_unreviewed_commit`` says every commit on the PR is already reviewed. When
    that reply was written AFTER the merge-candidate commit existed, the statement
    includes that commit, so the review on record covers it.

    The ordering is the whole safety condition. A commit made after the reply is one
    the bot said nothing about, so the reply must be strictly NEWER than the commit:

    - the reply's instant is the later of its ``updated_at`` / ``created_at`` — the
      moment it last said what it now says;
    - the commit's instant is ``merge_candidate_committed_at``;
    - every timestamp that reaches the comparison must match
      :data:`_ISO_UTC_TIMESTAMP`. An unreadable instant on either side yields no
      credit, and so does an equal one.

    ⚠ ``merge_candidate_committed_at`` is the time the commit was MADE, not the time
    it reached the PR. A commit made before the reply and pushed after it passes this
    comparison although the bot never saw it. The pipeline reads no push time, so
    this arm cannot close that gap; it is stated here rather than left implicit.

    Only a reply the recognition stack reads as a refusal AND whose condition is
    ``no_unreviewed_commit`` counts. A comment that merely names another commit is
    not such a reply and never reaches this arm.

    The newest covering reply is returned, so the disclosed id is deterministic.
    """
    commit_at = str(merge_candidate_committed_at or '')
    if not _ISO_UTC_TIMESTAMP.match(commit_at):
        return ''
    covering: list[tuple[str, str]] = []
    for comment in comments:
        if bot_kind_for_author(comment.get('author') or 'unknown') != bot_kind:
            continue
        body = str(comment.get('body') or '')
        if not _is_refusal_notice(body, bot_kind):
            continue
        if refusal_condition(body, bot_kind) != REFUSAL_CONDITION_NO_UNREVIEWED_COMMIT:
            continue
        stamps = [
            stamp for stamp in (str(comment.get('updated_at') or ''), str(comment.get('created_at') or '')) if stamp
        ]
        if not stamps or not all(_ISO_UTC_TIMESTAMP.match(stamp) for stamp in stamps):
            continue
        reply_at = max(stamps)
        if reply_at > commit_at:
            covering.append((reply_at, str(comment.get('id') or 'unknown')))
    return max(covering)[1] if covering else ''


#: ``stored_zero_state`` values in the fetch result. A pass in which no comment
#: survived the filters stored nothing, and ``count_stored: 0`` alone cannot say
#: which of three different situations produced that zero. Exactly one of the three
#: names it; the fourth value marks a pass the question does not apply to.
#:
#: ``unreachable`` — the pass could not reach a review: the fetch was not proven
#: complete, the merge-candidate read failed, or a bot refused (recognised or not).
ZERO_STATE_UNREACHABLE = 'unreachable'
#: ``covered_clean`` — at least one bot is credited with a review and nothing
#: survived the filters: the review found nothing to file.
ZERO_STATE_COVERED_CLEAN = 'covered_clean'
#: ``no_coverage`` — the pass was fully readable, but no bot is credited with a
#: review, so there was nothing that could have found anything.
ZERO_STATE_NO_COVERAGE = 'no_coverage'
#: ``not_applicable`` — at least one comment survived every filter, whether stored
#: by this pass, already stored by an earlier one, or rejected by the store (which
#: the ``(producer-mismatch)`` Q-Gate reports). The pass found something, so none of
#: the three zeros describes it.
ZERO_STATE_NOT_APPLICABLE = 'not_applicable'

#: ``stored_zero_state_source`` — where the verdict came from. No persisted
#: coverage state exists for this verb to read, so the verdict is always derived
#: from the sets this pass computed, and the result says so.
ZERO_STATE_SOURCE_LOCAL = 'derived_locally'


def _stored_zero_state(
    survivor_count: int,
    *,
    fetch_complete: bool,
    head_resolved: bool,
    refusal_count: int,
    credited_count: int,
) -> str:
    """Name which zero a pass that stored nothing is, from the sets it already computed.

    Precedence is fixed and load-bearing. ``unreachable`` wins over both other zeros:
    an incomplete fetch, an unreadable merge candidate, or any refusal in the same
    pass means some review may exist that this pass could not see or that declined
    to run, so ``covered_clean`` — the one value a consumer may read as "reviewed and
    clean" — must be unreachable whenever any of them holds. Only a fully readable
    pass with no refusal reaches the other two, split on whether any bot is credited.

    No second discrimination is built: every input is a count or flag the fetch
    already produced for its own result.
    """
    if survivor_count > 0:
        return ZERO_STATE_NOT_APPLICABLE
    if not fetch_complete or not head_resolved or refusal_count > 0:
        return ZERO_STATE_UNREACHABLE
    if credited_count > 0:
        return ZERO_STATE_COVERED_CLEAN
    return ZERO_STATE_NO_COVERAGE


def _review_instant(review: dict) -> str:
    """Return the instant ``review`` was last written, or ``''`` when none is comparable.

    The later of ``updated_at`` / ``created_at``, taken over the values that match
    :data:`_ISO_UTC_TIMESTAMP` only. A value of any other shape does not sort against
    that shape, so it is left out of the comparison instead of being allowed to outrank
    a well-formed one. ``''`` sorts below every well-formed timestamp, so a review with
    no comparable timestamp never displaces one that has one.
    """
    stamps = [
        stamp
        for stamp in (str(review.get('updated_at') or ''), str(review.get('created_at') or ''))
        if _ISO_UTC_TIMESTAMP.match(stamp)
    ]
    return max(stamps) if stamps else ''


def _reviews_at_another_commit(
    raw_comments: list[dict], credited_bots: list[str], merge_candidate_sha: str
) -> list[dict[str, str]]:
    """Name each credited append-per-review bot none of whose reviews covers the merge candidate.

    DISCLOSURE ONLY. The result changes no participation set and no verdict: every
    bot it names stays in ``participated_bots`` exactly as it was credited.

    A bot is named when all of these hold:

    - it is credited, and its registry record declares
      ``participation_requires_update: false`` — it posts a new review per pass, so
      the commit a review was submitted against is the commit that review covered.
      An in-place re-reviewer is left out on an ASSUMPTION, not an observation:
      that its review keeps the commit it was first submitted against however often
      it is edited. No edited review was read from the provider to confirm it. Its
      currency is already decided by the currency test, so no verdict rests on this;
    - at least one of its admissible ``review_body`` comments carries a review commit
      (``commit_id``, as the provider reported it);
    - none of those commits is the merge candidate.

    Each record is ``{bot_kind, review_id, review_commit_sha}`` and names the bot's
    most recently written such review. "Most recently written" is decided by
    :func:`_review_instant`, which compares well-formed ISO-UTC timestamps only; among
    reviews none of which carries one, the first in provider order is named.

    Nothing is named when ``merge_candidate_sha`` is empty: with no merge candidate
    to compare against, no review can be placed at another commit. A review whose
    commit the provider did not report is not evidence either way and is skipped.
    An empty result is therefore not a statement that every credited review covers
    the merge candidate.
    """
    candidate = (merge_candidate_sha or '').strip().lower()
    if not candidate:
        return []
    disclosed: list[dict[str, str]] = []
    for bot in credited_bots:
        if bot_registry.participation_requires_update(bot):
            continue
        reviews = [
            comment
            for comment in raw_comments
            if comment.get('kind') == 'review_body'
            and str(comment.get('commit_id') or '').strip()
            and bot_kind_for_author(comment.get('author') or 'unknown') == bot
            and not _is_refusal_notice(str(comment.get('body') or ''), bot)
            and _is_participation_evidence(comment, bot)
        ]
        if not reviews:
            continue
        if any(str(review['commit_id']).strip().lower() == candidate for review in reviews):
            continue
        newest = max(reviews, key=_review_instant)
        disclosed.append(
            {
                'bot_kind': bot,
                'review_id': str(newest.get('id') or 'unknown'),
                'review_commit_sha': str(newest['commit_id']).strip().lower(),
            }
        )
    return disclosed


def _reported_commit_matches_candidate(comment: dict, merge_candidate_sha: str) -> bool:
    """Whether ``comment``'s OWN reported commit is the merge candidate.

    A per-review artifact — a comment the bot publishes afresh for each pass, rather
    than editing one comment in place — was submitted against exactly one commit, and
    the provider reports that commit as ``commit_id``. Two answers are NOT evidence of
    covering the merge candidate, and both are fail-closed:

    - a reported commit that is some other commit: the artifact proves a review of an
      earlier head, which is what ``stale_participation_bots`` exists to name; and
    - NO reported commit: a review the provider could not place is not a review of the
      merge candidate, so it cannot discharge a required reviewer's obligation. This is
      the PLAN-LB-26 shape, where inline comments carrying ``commit_id: ''`` were
      credited while the same bot refused the merge candidate for quota.

    An unreadable merge candidate has nothing to compare against and returns ``False``;
    the caller routes that case to ``undecidable_participation_bots`` rather than to
    stale, because re-triggering cannot fix a failed head read.
    """
    candidate = (merge_candidate_sha or '').strip().lower()
    reported = str(comment.get('commit_id') or '').strip().lower()
    return bool(candidate) and bool(reported) and reported == candidate


def _evidence_named_verdict(comment: dict, merge_candidate_sha: str) -> bool | None:
    """What a comment's OWN evidence says about which commit it reviewed.

    Three shapes name a commit, in precedence order:

    1. a review-coverage marker in the body — the bot's structured claim, whose
       ``kind`` also says whether the review finished (``review_coverage_verdict``);
    2. the provider's reported ``commit_id`` on the record — the commit a per-review
       artifact was submitted against;
    3. a full commit id written into the body (``named_commit_currency``).

    ``None`` means the evidence names no commit at all, which is the ONLY state in
    which the ledger arms decide. A named commit, by contrast, is a claim: ``False``
    from any of the three never falls through to an arm that would credit an edit.
    """
    if not (merge_candidate_sha or '').strip():
        return None
    body = str(comment.get('body') or '')
    coverage = review_coverage_verdict(body, merge_candidate_sha)
    if coverage is not None:
        return coverage
    reported = str(comment.get('commit_id') or '').strip()
    if reported:
        return reported.lower() == merge_candidate_sha.strip().lower()
    return named_commit_currency(body, merge_candidate_sha)


#: A reviewer bot's statement that a finding was fixed, as the WHOLE of what it says
#: ("✅ Addressed in commit abc1234", "This was fixed in `abc1234`. Thanks!"). Matched
#: against lower-cased, whitespace-collapsed prose with ``fullmatch``: a comment that
#: acknowledges the fix and says anything else beside it does not match, so what it
#: adds is filed. The commit is required, as in the lane's own acknowledgement reading: a
#: bare "fixed" also occurs inside a restatement of the defect. After "commits" it may name
#: several, as a range ("commits abc1234 to def5678") or a list. The pattern only places
#: the words that must be commits; whether each is one is ``commit_tokens``' answer, the
#: single commit recogniser. A question mark and a strike mark are no mere punctuation
#: beside the statement: one asks whether it was fixed, the other withdraws the statement.
_COMMIT_SEPARATOR = r'(?:,? (?:to|and) |, ?)'
_FIX_ACKNOWLEDGEMENT = re.compile(
    r'[^a-z0-9?~]*(?:(?:this|it)(?: issue| comment| finding)? (?:has been|was|is) (?:now )?)?'
    r'(?:addressed|fixed|resolved) in '
    r'(?:(?:commit )?`?(?P<commit>[0-9a-z]+)`?'
    rf'|commits (?P<commits>`?[0-9a-z]+`?(?:{_COMMIT_SEPARATOR}(?!thank)`?[0-9a-z]+`?)*))'
    r'[^a-z0-9?~]*(?:thanks?(?: you)?[^a-z0-9?~]*)?'
)

#: An HTML comment: a marker a bot puts around its text, and no word of it.
_HTML_COMMENT = re.compile(r'<!--.*?-->', re.DOTALL)

#: What :func:`_post_resolution_classification` answers for a comment in a resolved thread.
_RESOLVED_FILE = 'file'
_RESOLVED_REPLY = 'reply'
_RESOLVED_OPENING = 'opening'
_RESOLVED_NOISE = ''


def _states_only_a_fix(prose: str) -> bool:
    """Whether lower-cased, whitespace-collapsed ``prose`` is one fix acknowledgement naming its commits.

    One named word that is no commit leaves the whole statement unread.
    """
    match = _FIX_ACKNOWLEDGEMENT.fullmatch(prose)
    if match is None:
        return False
    named = re.split(_COMMIT_SEPARATOR, match.group('commits') or match.group('commit'))
    return all(commit_tokens(word) == [word] for word in (name.strip('`') for name in named))


def _is_fix_acknowledgement(body: str) -> bool:
    """Whether the commenter's own prose is a fix acknowledgement and nothing else."""
    return _states_only_a_fix(_own_prose(_HTML_COMMENT.sub(' ', body)))


def _ends_with_fix_acknowledgement(body: str) -> bool:
    """Whether the last line of ``body`` is a fix acknowledgement on a line of its own.

    A reviewer bot discharges its own finding by appending the acknowledgement to its
    original comment, below the defect text. The acknowledgement must be the whole last
    line: "not addressed in abc1234" at the end of a sentence is the opposite statement.
    """
    lines = [line for line in _HTML_COMMENT.sub(' ', body).splitlines() if line.strip()]
    return bool(lines) and _states_only_a_fix(' '.join(lines[-1].split()).lower())


def _thread_positions(comments: list[dict]) -> list[int]:
    """Each comment's position within its own thread, in fetch order.

    The first comment fetched for a thread opens it; every later one replies.
    Keyed by list index — never by comment id, which synthetic and provider
    records do not guarantee unique — so the reply test below counts in the
    order the provider returned the thread.
    """
    seen: dict[str, int] = {}
    positions: list[int] = []
    for comment in comments:
        thread_id = str(comment.get('thread_id') or '')
        position = seen.get(thread_id, 0) if thread_id else 0
        positions.append(position)
        if thread_id:
            seen[thread_id] = position + 1
    return positions


def _post_resolution_classification(comment: dict, position_in_thread: int) -> str:
    """Classify a resolved-thread comment as file, reply, opening or noise.

    Only a REVIEWER-BOT comment can reopen a resolved thread: a human reply
    after the resolution is noise. Three evidence shapes decide for a bot:

    * a record carrying ``thread_resolved_at`` with a ``created_at`` (falling
      back to ``updated_at``) places the comment: strictly after the resolution
      it is :data:`_RESOLVED_FILE` and goes through the ordinary pre-filters —
      the refusal stage included, so a refusal-shaped follow-up is classified
      as a refusal, never filed as feedback — and otherwise it is the handled
      original, :data:`_RESOLVED_NOISE`;
    * with no resolution time reported, a bot thread REPLY (the provider's
      ``thread_reply``/``reply_to_id``, or a non-opening position in its
      thread) is :data:`_RESOLVED_REPLY`: nothing shows that the resolution
      answered it, so the caller files it unless it only acknowledges the fix;
    * the bot comment that OPENS the thread is :data:`_RESOLVED_OPENING`: the
      resolution answered it, and the caller reads it again only when the
      store holds its finding under another edit term.

    Timestamps decide only in the one shape they are comparable in: both stamps
    must match :data:`_ISO_UTC_TIMESTAMP`. An unparseable or missing stamp
    places nothing, so the classification falls back to the reply test above
    rather than comparing strings of heterogeneous shapes.
    """
    if not bot_kind_for_author(comment.get('author') or 'unknown'):
        return _RESOLVED_NOISE
    resolved_at = str(comment.get('thread_resolved_at') or comment.get('resolved_at') or '').strip()
    posted_at = str(comment.get('created_at') or comment.get('updated_at') or '').strip()
    if _ISO_UTC_TIMESTAMP.match(resolved_at) and _ISO_UTC_TIMESTAMP.match(posted_at):
        return _RESOLVED_FILE if posted_at > resolved_at else _RESOLVED_NOISE
    is_reply = bool(comment.get('thread_reply')) or bool(comment.get('reply_to_id')) or position_in_thread > 0
    return _RESOLVED_REPLY if is_reply else _RESOLVED_OPENING


def _resolved_comment_is_read(
    comment: dict,
    classification: str,
    existing_comment_keys: set[tuple[str, str, str]],
    stored_comment_hashes: dict[tuple[str, str], str],
) -> bool:
    """Whether a resolved-thread comment goes on to the filing stages.

    A bot reply that nothing places before the resolution is read unless it only
    acknowledges the fix. A bot's opening comment is read only as an EDIT of a finding
    the store already holds — the same comment under another edit term — and not when
    the edit appended the acknowledgement; the dedup stage then rewrites that finding
    and files no second one. An opening comment the store never held was answered by
    the resolution.
    """
    body = str(comment.get('body') or '')
    if classification == _RESOLVED_FILE:
        return True
    if classification == _RESOLVED_REPLY:
        return not _is_fix_acknowledgement(body)
    if classification != _RESOLVED_OPENING:
        return False
    bot_kind = bot_kind_for_author(comment.get('author') or 'unknown') or ''
    comment_id = comment.get('id') or 'unknown'
    if (bot_kind, comment_id) not in stored_comment_hashes:
        return False
    if (bot_kind, comment_id, _comment_edit_term(comment)) in existing_comment_keys:
        return False
    return not _ends_with_fix_acknowledgement(body)


def cmd_fetch_findings(args):
    """Producer-side FIND verb: fetch + pre-filter + file one finding per surviving comment.

    Pre-filters applied in order:
    1. Already-resolved threads — skipped (``count_skipped_noise``); the thread
       owner addressed them. The exceptions, classified by
       :func:`_post_resolution_classification` and decided by
       :func:`_resolved_comment_is_read`: a reviewer-bot comment that post-dates
       the resolution, and a bot reply that no resolution time places before it,
       are FILED through the stages below unless the reply only acknowledges the
       fix; and an edit of a bot's opening comment rewrites the finding the store
       holds for it. The dedup stage keeps each at one finding across fetches.
    2. REFUSALS — a comment recognized by ``_github_pr._is_refusal_notice`` as the
       bot DECLINING to review. Counted in ``count_skipped_refusal``, NEVER in
       ``count_skipped_noise``, and the refusing bot is named in ``refused_bots``.
       It files no ``pr-comment`` finding: a refusal is a signal ABOUT the review,
       not feedback about the code, so the operator is never asked to triage it.
    3. SELF-AUTHORED RESPONSE — the batched disposition comment ``post_responses``
       itself posted, recognized by ``_is_self_authored_response``: authored by the
       workflow identity (read at most once per fetch via ``_resolve_workflow_login``,
       and only when a comment carries a transmission shape or is a registered
       trigger) AND opening with the
       batched-response heading. Counted in ``count_skipped_self_response``, NEVER
       in ``count_skipped_noise`` (it is our own output, not noise), and files no
       finding — re-ingesting it is the non-terminating barrier loop this stage
       exists to close. An unresolved identity falls back to the heading-only test
       and is disclosed as ``workflow_identity: unresolved``.
    3b. EMITTER BYPASS — a workflow-authored comment carrying the batch structural
       signature but NOT the heading (``_is_emitter_bypass``). Files no finding,
       counted in ``count_skipped_emitter_bypass``, and persisted as ONE
       ``(emitter-bypass)`` Q-Gate finding per fetch through
       ``add_qgate_finding_checked`` (``emitter_bypass_hash_id``; a rejected
       persist surfaces as ``emitter_bypass_persist_failed``), so the re-key on
       identity keeps the bypass detectable instead of swallowing it.
    3c. OWN TRIGGER — a re-review trigger this workflow posted, excluded by
       PROVENANCE (``_is_own_trigger_comment``): authored by the workflow identity
       AND a stripped body equal to a registered trigger. Files no finding, counted
       in ``count_skipped_own_trigger`` (NEVER in ``count_skipped_noise``), and
       recorded once per exclusion in ``own_trigger_exclusions`` as
       ``{comment_id, trigger}`` so the result says how many and why. An
       exact-trigger body from any other author, or under an unresolved identity,
       keeps the noise disposition of stage 4; a body that merely quotes a trigger
       is ingested.
    4. Obvious text noise — matched via ``_is_obvious_noise`` (lgtm, bot sigs, etc.),
       counted in ``count_skipped_noise``. This is also where a reviewer bot's
       ACKNOWLEDGMENT reply is dropped — its confirmation that a command was received
       (the registry ``acknowledgment_patterns``), which is the reply to a trigger and
       carries no finding. A refusal the stack can read is taken at stage 2 first, and
       the enumerative arm at stage 5 never sees an acknowledgment, so it is neither
       stored as a ``pr-comment`` finding nor reported as an unrecognised refusal.
    5. UNRECOGNISED REFUSAL — a comment the enumerative arm
       (``_github_pr._is_unrecognised_refusal``) reads as a refusal no earlier arm
       matched. Counted in ``count_skipped_refusal`` alongside stage 2 (so
       ``expected_stored`` stays balanced and the ``(producer-mismatch)`` Q-Gate
       cannot fire on this branch), reported in ``unrecognised_refusal``, and files
       no finding. It runs HERE — after the noise filter, not beside stage 2 —
       because a bot's own declared clean-review text must already have been dropped
       before a short anchor-less body can be read as a refusal.
    6. Cross-iteration duplicate — a ``(bot_kind, comment_id, edit_term)`` key already
       present in the store, counted in ``count_skipped_duplicate``. The EDIT TERM is
       the comment's ``updated_at``, or a body digest when the provider supplied none,
       so an unchanged re-fetch dedupes while an in-place-edited comment presents as
       NEW INFORMATION. A comment whose ``(bot_kind, comment_id)`` is stored under a
       different edit term UPDATES that finding in place (``update_finding_text``),
       never files a second one. A pending finding takes the latest body under
       ``raw_input.body``, the new edit term and the current ``reviewed_commit_sha``.
       A resolved finding whose body CHANGED takes the same and is reopened to
       pending (disposition, fix stamp and ``responded`` marker cleared), so the new
       content is triaged. A resolved finding whose body is IDENTICAL records only
       the new edit term and keeps its resolution, its text and its
       ``reviewed_commit_sha`` — the anchor phase-6-finalize 7c searches after for a
       ``fixed`` finding's inline-fix commit. Counted in ``count_updated_edited``
       (with the rewritten ``updated_edited_hash_ids``; a reopen is also named in
       ``reopened_edited_hash_ids``), never in ``count_stored``, and subtracted from
       ``expected_stored``. A finding stored before the term existed carries none,
       and dedupes on the two-term key against any edit term.

    ``self_response_loop_detected``: true when a single fetch observed
    ``count_self_response_current_cycle >= _SELF_RESPONSE_LOOP_BOUND``. Every turn
    of the respond → re-fetch cycle leaves one permanent response comment on the
    PR, so the PR's own comment list IS the iteration counter — no new state store
    and no new config key. The counter is the CURRENT cycle's trailing run of
    self-responses (``_current_cycle_self_response_count``), NOT the cumulative
    ``count_skipped_self_response``: this fetch is ``unresolved_only=False``, so the
    cumulative figure spans every cycle the PR ever completed and would report a
    loop on any PR that merely converged three normal times. Both counts are
    reported — the cumulative one is the honest total of what the filter dropped,
    the current-cycle one is the loop predicate. On detection the producer files a
    ``(self-response-loop)`` Q-Gate finding through ``add_qgate_finding_checked``,
    so exhaustion is a REPORTED coverage gap requiring an operator decision rather
    than a silent pass; a rejected persist surfaces as
    ``self_response_loop_persist_failed``. The enclosing ``status`` stays
    ``success`` — the fetch itself succeeded.

    Containment: the untrusted comment ``body`` is quarantined under
    ``raw_input.{body}`` — never embedded raw in the top-level ``detail``. The
    ``detail`` carries only trusted, producer-built structured metadata
    (pr_number, kind, author, thread_id, comment_id, path, line) so the triage
    read surface stays clean-by-construction until the batched
    ``manage-findings ingest`` pass promotes the validated body.

    Fail-loud on an UNREACHED findings store too: the cross-iteration dedup reads
    the plan's stored ``pr-comment`` findings, and a plan directory absent from the
    resolved root makes that read a refusal carrying no ``findings`` key. It is
    returned verbatim (``error: findings_store_unresolved``) rather than read as an
    empty key set, which would present the PR's whole comment history as unfiled. A
    resolved store that has simply filed nothing yet is unaffected and still fetches.

    Fail-loud: returns a typed ``unconfigured`` status (not a silent success)
    when GitHub is not authenticated. ``count_fetched`` vs ``count_stored``
    mismatches are recorded as a ``qgate`` finding with title prefix
    ``(producer-mismatch)`` so the LLM sees them in ``manage-findings qgate list``.
    When that mismatch finding is itself REJECTED by the persist primitive (status
    outside ``QGATE_PERSIST_OK``), the result carries ``qgate_persist_failed: true``
    plus the rejected finding's content and the primitive's message, so no caller
    can read a clean ``fetch_findings`` result while the mismatch finding was lost.
    The enclosing ``status`` stays ``success`` — it reports the fetch, which did
    succeed.

    ``fetch_complete`` / ``capped_connections``: the coverage of the provider fetch
    every count above is computed over. ``fetch_complete`` is True only when the
    provider proved every connection read to its end (``fetch_comments`` reads an
    absent claim as not complete); ``capped_connections`` carries the provider's
    ``{connection, observed, cap, total, capped}`` record for each connection that
    was not. A capped fetch still stores what it fetched — it is reported as
    incomplete, never published as the PR's whole comment set.

    ``stored_zero_state`` / ``stored_zero_state_source``: which zero a pass that
    filed nothing is, because ``count_stored: 0`` alone is equally the signature of a
    review that found nothing, of no review at all, and of a fetch that never
    reached one. ``unreachable`` — the fetch was not proven complete, the merge
    candidate could not be read, or any refusal (recognised or unrecognised) was seen
    — outranks both others, so none of those can surface as ``covered_clean`` (a bot
    is credited and nothing survived the filters); ``no_coverage`` is a fully
    readable pass that credits no bot. ``not_applicable`` marks a pass in which a
    comment survived every filter — stored now, already stored by an earlier pass,
    rejected by the store, or reported as a post-resolution follow-up (a survivor
    only since follow-ups were reported; it keeps the pass from reading clean).
    The verdict is derived by ``_stored_zero_state`` from
    counts and flags this verb already computes, and ``stored_zero_state_source``
    names that provenance (``derived_locally``).

    ``participated_bots``: the EVIDENCE-TYPED participation set — one
    ``{bot_kind, evidence_kind}`` record per bot proven to have reviewed this diff,
    computed BEFORE any noise / duplicate / resolved filtering (so a bot whose
    comments were entirely noise-filtered or entirely already-resolved is still
    credited). A bot qualifies only when an observed comment's ``kind`` is one of
    the publish shapes its registry record declares in ``participation_evidence``
    — the mere presence of some comment resolving to its login is NOT evidence —
    and, when the record gates that shape on a content marker
    (``participation_evidence_markers``), only when the body carries it; an
    ungated shape credits on the shape alone (``_is_participation_evidence``).
    For a bot whose record sets ``participation_requires_update`` (it re-reviews by
    editing one persistent comment in place) the record additionally requires the
    comment to prove a review of the MERGE CANDIDATE commit
    (``_reviewed_at_merge_candidate``), so a comment reviewed against an earlier
    commit cannot credit it with reviewing the tree being merged. The credit is an
    SHA comparison against the current PR HEAD, read from the plan-scoped currency
    ledger — the ``(reviewed_commit_sha, updated_at)`` at which each such comment was
    last credited. The ledger is blind to the STORAGE axis: a comment stored as a
    finding and one dropped as noise record alike. It is NOT blind to the currency
    verdict — a row is written or refreshed only for a comment that PASSED the currency
    test on this fetch, and a comment that FAILED leaves its row exactly as it stood
    (unchanged if it had one, absent if it had none). Staging a failing comment would
    stamp the current HEAD onto stale evidence, so the next fetch would read
    ``recorded_sha == merge_candidate_sha`` and credit the comment this fetch had just
    rejected. Because it is a pure comparison that consumes no observation
    state, the verdict is idempotent **while the merge candidate remains resolvable**:
    re-running the fetch at the same HEAD returns the same answer, closing the observer
    effect the old first-presence arm had. The qualification names the one sequence that
    refutes the unconditional claim — a fetch at the SAME HEAD whose head-SHA read fails
    yields the undecidable outcome instead of the credit, so the answer changed without
    any observation state being consumed. An in-place EDIT is not a credit: it moves the
    comment, not the ledger's anchor, so it adds nothing on top of the arms that already
    place a comment (its own named commit, or a recorded SHA equal to the merge
    candidate) and never places one those arms reject.

    One arm outranks the ledger: a comment of such a bot whose OWN EVIDENCE names a
    commit is decided by that commit, whatever its timestamps or edit history say.
    ``_evidence_named_verdict`` ranks three shapes: a review-coverage marker in the
    body (``_github_pr.review_coverage_verdict``, whose ``kind`` also decides whether
    the review finished), the provider's reported ``commit_id``, and a full commit id
    written into the body (``_github_pr.named_commit_currency``). A comment whose
    evidence names no commit, and every comment on a fetch whose merge candidate could
    not be read, is decided by the ledger exactly as described above.

    ``stale_participation_bots``: where that currency-test failure now GOES, instead
    of being discarded. Same ``{bot_kind, evidence_kind}`` record shape as
    ``participated_bots``, carrying one entry per bot whose observed comment was
    ALREADY admissible evidence — a declared publish shape, carrying its content
    marker where one is declared — but which failed the
    ``participation_requires_update`` currency test. The proven set is subtracted
    before emitting, so a bot with one stale and one fresh comment appears only in
    ``participated_bots``. The completeness layer consumes it as
    ``--stale-participation-bots`` and classifies the bot ``participated_stale``
    rather than ``absent`` — two states whose remedies are opposite, since a stale
    publish is re-triggered while a true absence is escalated.

    ``reply_covered_participation_bots``: the one way out of the stale set that is
    not a fresh review. A bot the currency test left stale is credited — moved into
    ``participated_bots`` — when its own ``no_unreviewed_commit`` reply (it said every
    commit is already reviewed) is strictly newer than the merge-candidate commit
    (``_stale_review_covered_by_reply``). Each such bot is listed here as
    ``{bot_kind, evidence_kind, reply_comment_id}``, so the credit names the reply it
    rests on. A reply older than the commit, an unreadable instant on either side, and
    an unreadable merge candidate all leave the bot stale. The credit applies on either
    ground the bot went stale on — a failed ledger test, or a comment that names
    another commit: the named-commit arm marks that comment stale, and the bot's own
    newer reply then credits the bot. No currency-ledger row is
    staged for this credit, so it is re-derived from the reply on every fetch.

    ``reviewed_other_commit_bots``: DISCLOSURE ONLY, for the bots the currency test
    does not reach. One ``{bot_kind, review_id, review_commit_sha}`` record per
    credited bot that posts a new review per pass
    (``participation_requires_update: false``) and none of whose admissible
    ``review_body`` comments was submitted against the merge candidate
    (``_reviews_at_another_commit``). Every bot named here is ALSO in
    ``participated_bots``: the field moves no bot between sets and changes no verdict,
    so a required bot named here still satisfies the quorum. It is empty when the
    merge candidate could not be read and skips a review whose commit the provider
    did not report, so an empty list is not a claim that every credited review
    covers the merge candidate.

    ``merge_candidate_sha_resolved`` / ``undecidable_participation_bots``: the THIRD
    outcome, for when the merge candidate itself could not be read.
    ``fetch_pr_head_sha`` returns '' on ANY failure path, so the flag reports only
    whether the read produced a SHA — never a verdict an operator can act on. A
    currency-subject bot whose comment was already admissible evidence — a declared
    publish shape, carrying its content marker where one is declared — on such a fetch
    is reported in ``undecidable_participation_bots`` (same ``{bot_kind, evidence_kind}``
    shape, proven set subtracted) and in NEITHER other set: not credited, because
    nothing anchors the credit; and not stale, because stale prescribes re-triggering a
    review, which cannot fix a failed head read. Disjointness from
    ``stale_participation_bots`` is structural — the head read is per-fetch, so a fetch
    either resolved the candidate or did not.

    ⚠ ``undecidable_participation_bots`` has ONE consumer: the ``no_unreviewed_commit``
    recovery of the ``automatic-review`` step (its "Rate-limit refusal recovery"
    Branch 6), which reads a bot named here as ``--review-on-record undecidable`` so
    that ``github_re_review recovery-action`` resolves ``unmeasured`` and nothing is
    posted on a review state nobody could read. ``review_completeness``'s taxonomy has
    no member for this state, so the participation classifier does not route on it: a
    bot named here is in neither set that classifier counts and is held as unproven.
    Widening the classifier is a separate plan, for which this field is the
    prerequisite.

    A bot declaring no evidence shape resolves FAIL-CLOSED — it can never be proven
    a participant. This proves PARTICIPATION only, never review QUALITY: the
    consumer must not read a satisfied participation set as a reviewed diff.

    ``refused_bots``: the sorted list of bot_kinds observed publishing a REFUSAL —
    a rate-limit / quota / size-ceiling notice posted in place of a review,
    recognized through ``_github_pr._is_refusal_notice``, which consults the arms of
    the refusal-recognition stack answerable before the noise filter (see
    ``_github_pr.REFUSAL_LAYERS`` for the arms currently defined). A refusal no arm
    at that position matched is picked up by the enumerative arm immediately after
    the noise filter and reported in ``unrecognised_refusal`` instead — see that
    field. This is the producer-side refusal channel the completeness / quorum layer
    consumes as ``--refused-bots``, so it can classify the bot into a refusal member
    instead of inferring absence from silence. That classification maps the bot's
    declared ``rate_limit_class`` BY DEFAULT, and TWO per-refusal observations
    displace that default — a diff-size ceiling resolves ``refused_structural``, and a
    refusal no recognition arm could read resolves ``refused_unknown`` whatever the
    bot's declared class says, because nothing about an unreadable notice is known.
    Both outrank the class because the class is declared per BOT while each of them is
    observed per REFUSAL. The mapping and its overrides are
    ``review_completeness``'s to state; it is deliberately not restated as a fixed
    correspondence here, so an override added there needs no edit in this docstring.
    A refusing comment
    is excluded from ``participated_bots`` — a refusal is positive evidence the bot
    did NOT review — and files no finding, so it never reaches operator triage. A
    refusal from an unregistered login is still dropped from the store but cannot
    be attributed, so it contributes to ``count_skipped_refusal`` without naming a
    bot here.

    ``unrecognised_refusal``: one record per comment the ENUMERATIVE arm recognised
    — a refusal that reached no arm consulted ahead of it. Distinct
    from ``refused_bots`` and never folded into it: those name a refusal the stack
    could READ, this one names a refusal it could only detect. Each record carries
    ``{bot_kind, layer, excerpt}`` plus the mechanism that closes the gap —
    ``registry_file``, ``registry_field`` and ``remedy``. ``layer`` is the third
    member of the shared vocabulary (``_github_pr.REFUSAL_LAYER_ENUMERATIVE``), so a
    reader of this record and a reader of a re-review refusal record are reading one
    vocabulary. The record is a REACHABLE remedy rather than a description of one:
    the excerpt is the phrasing to add, ``registry_file`` is the file to add it to,
    ``registry_field`` is the field, and the outcome is recorded because the next
    fetch reclassifies that same body through the registry arm instead. The bot is
    also denied participation credit when EVERY one of its publish-shape comments was
    an unrecognised refusal (see ``participated_bots``); a bot with any genuine review
    keeps its credit and the record stays a diagnostic.

    ``refusal_pattern_drift``: one ``{bot_kind, layer}`` record per bot whose
    recognition arms DISAGREED on a refusal — ``layer`` names the arm that fired
    ALONE, read from the shared ``_github_pr.REFUSAL_LAYERS`` vocabulary. Derived
    from the ``_github_pr.refusal_layers`` provenance seam at the filing pre-filter
    only, and scoped to comments arriving in one of the bot's declared
    ``participation_evidence`` publish shapes.

    A ``structural_fallback`` value is the actionable one: the notice was caught by
    SHAPE alone while the bot's own declared ``refusal_patterns`` missed it, so that
    registry record has gone stale against the bot's current wording and the next
    rewording may clear the structural shape too — at which point the refusal is
    filed as review feedback and the bot is credited with a review it declined.
    Emitting it is what makes that decay observable BEFORE it fails, since the
    ``_is_refusal_notice`` boolean returns ``True`` whether one arm fired or both.

    Deduped on ``(bot_kind, layer)`` — drift is a property of the bot's declared
    wording, not of each comment carrying it. Diagnostic ONLY: it changes no
    verdict, denies no participation credit, and gates nothing; a bot appearing here
    was still correctly recorded as having refused.

    ``refused_causes``: one ``{bot_kind, cause}`` record per refusing bot, ``cause``
    in ``{size, quota}`` — the orthogonal CAUSE axis (``_github_pr.refusal_cause``),
    distinct from ``rate_limit_class``'s awaitability. It names the remedy a refusal
    calls for: ``size`` (the diff is over a per-PR ceiling → a smaller diff) vs
    ``quota`` (a rate/budget limit → backoff). ``size`` is sticky per bot — a bot that
    posted both a size ceiling and a quota notice on this PR records ``size``. Forwarded
    to ``review_completeness check --refused-causes``.

    ``refused_size_caps``: one ``{bot_kind, cap}`` record per bot whose SIZE refusal
    stated the ceiling it refused over (``_github_pr.refusal_size_cap``). Sparse by
    design — a bot that refused for quota states no diff ceiling, and a size notice
    that states no figure yields no record — so an absent entry is an UNKNOWN cap the
    consumer reports as unknown rather than defaulting to one nobody observed. It is
    what makes a recorded coverage gap auditable against the diff that was actually
    refused. Forwarded to ``review_completeness check --refusal-size-caps``.

    ``measured_diff_size``: how big the refused diff actually was, as
    ``"{n} changed lines"`` — the OTHER half of an auditable gap, since a cap without
    the size that hit it is a claim the reader must take on trust. Measured ONLY when a
    size refusal was seen, so the extra provider round-trip is paid on the rare branch
    that needs it and never on the common path. ``''`` when no size refusal occurred or
    the read failed — UNKNOWN, never ``0``, which would read as an empty diff being
    refused for being too big. Its unit rides inside the value and is deliberately not
    the reviewer's unit (see ``_github_pr.measure_diff_size``), so the two figures are an
    order-of-magnitude comparison rather than an equality check. Forwarded to
    ``review_completeness check --measured-diff-size``.

    ``unclassified_bots``: the sorted list of bot_kinds that participated but
    appear in NEITHER ``--required-bots`` nor ``--optional-bots``. Per the
    warn-but-ingest rule these comments are **still ingested** — the two lists
    carry classification, not admission — and the bot is named here so the caller
    can surface the configuration gap. Dropping them would let a configuration
    omission silently destroy real review signal.
    """
    from _findings_core import (
        add_finding,
        add_qgate_finding_checked,
        query_findings,
        update_finding_text,
    )

    pr_number: int = args.pr_number
    plan_id: str = args.plan_id

    # Participation classification: --required-bots / --optional-bots each carry a
    # comma-joined set of bot_kinds, split at read time. Their union is the set of
    # CLASSIFIED bots. Neither list admits or drops anything — a comment whose
    # derived bot_kind is outside the union is still ingested and its bot is
    # reported in ``unclassified_bots`` (the warn-but-ingest rule). Human comments
    # (bot_kind is None) are never classified; the notion is bot-scoped.
    classified_bots: set[str] = set()
    for _raw in (getattr(args, 'required_bots', None), getattr(args, 'optional_bots', None)):
        if _raw:
            classified_bots.update(b.strip() for b in _raw.split(',') if b.strip())

    # Fail-loud config guard — an unconfigured provider must NOT report a silent
    # zero-findings success.
    is_auth, auth_err = _github.check_auth()
    if not is_auth:
        return _unconfigured_result('fetch_findings', auth_err)

    fetch_result = fetch_comments(pr_number, unresolved_only=False)
    if fetch_result.get('status') != 'success':
        return fetch_result

    raw_comments: list[dict] = fetch_result.get('comments') or []
    count_fetched = len(raw_comments)
    # Whether the fetched population is PROVEN whole, and which connections are not.
    # Carried into the result so a clipped fetch is never read as the PR's whole
    # comment set — every count below is computed over what was fetched.
    fetch_complete = fetch_result.get('complete') is True
    capped_connections = [record for record in fetch_result.get('connections') or [] if record.get('capped')]

    # The workflow's own identity — the account ``post_responses`` posts under —
    # read at most ONCE per fetch, and only when a comment carries a transmission
    # shape. It is the primary key of the self-response and emitter-bypass stages
    # below. ``None`` with ``unresolved`` is the degraded state: both stages fall back
    # to their heading-only behaviour and the result discloses it.
    workflow_login, workflow_identity = _resolve_workflow_login(raw_comments)

    # Cross-iteration phantom-loop guard: a resolution from a prior finalize
    # iteration cannot always be matched back to the comment on the next fetch
    # (``review_body`` comments carry no ``thread_id``, and even thread-bearing
    # bot comments can re-surface when HEAD advances). Without a dedup the
    # resolved comment re-enters as a fresh pending finding every time HEAD
    # advances, producing an endless finalize loop. Build the set of
    # ``(bot_kind, comment_id, edit_term)`` keys already recorded as ``pr-comment``
    # findings (regardless of resolution state) and skip any comment — from any
    # bot kind, thread-bearing or not — whose key is already present. The
    # ``legacy_comment_keys`` companion carries the two-term identities of findings
    # stored before the edit term existed; see ``_existing_pr_comment_keys``.
    #
    # The READ is settled first, because an unreached store and a store holding no
    # pr-comment finding yet are the same empty key set to the dedup — and the first
    # of the two would present a PR's whole comment history as unfiled and re-file
    # every comment. The refusal is returned verbatim rather than reduced to a count.
    findings_payload = _read_pr_comment_findings(query_findings, plan_id)
    if findings_payload.get('status') == 'error':
        return findings_payload
    existing_comment_keys, legacy_comment_keys = _existing_pr_comment_keys(findings_payload.get('findings') or [])
    stored_comment_hashes = _stored_pr_comment_hashes(findings_payload.get('findings') or [])

    # The MERGE CANDIDATE SHA — the current PR HEAD — is fetched up front (before the
    # participation loop, not only for the ingestion stamp below) because the currency
    # test now compares each comment's reviewed SHA against it. Empty string on any
    # failure path, and the currency test then FAILS CLOSED on every arm — SHA currency,
    # first observation, and edit movement alike — rather than crediting a review it
    # cannot tie to a commit. The affected bots are disclosed as
    # ``undecidable_participation_bots`` and the read itself as
    # ``merge_candidate_sha_resolved``.
    reviewed_commit_sha = _github.fetch_pr_head_sha(pr_number)

    # The merge candidate's OWN timestamp, read alongside its SHA. It guards the
    # first-observation arm: a comment whose timestamps predate the commit cannot be an
    # observation OF it. Empty string on any failure path, which the arm reads as
    # "ordering unknown" and therefore as no reason to withhold — an unreadable
    # timestamp introduces no new blocking.
    merge_candidate_committed_at = _github.fetch_pr_head_committed_at(pr_number)

    # The currency test (``_reviewed_at_merge_candidate``) reads the currency ledger
    # recorded by earlier fetches (see ``_CURRENCY_LEDGER_ARTIFACT``): per
    # ``participation_requires_update`` comment the plan has credited, the
    # ``(reviewed_commit_sha, updated_at)`` at that last credit. It is the SOLE currency
    # source, so a comment stored as a finding and a comment dropped as noise are
    # treated identically. ``existing_comment_keys`` (read above) stays the input to the
    # cross-iteration dedup (pre-filter 6), which asks a different question — dedup asks
    # "was this already STAGED as a finding?", currency asks "which commit did this
    # comment review, and has it been re-edited since?".
    currency_records = _recorded_currency_records(plan_id)

    # Participation signal for the completeness guard, derived BEFORE any noise /
    # duplicate / resolved filtering so a bot whose comments were all
    # noise-filtered (count_stored 0) or all already-resolved is still credited.
    #
    # Participation is EVIDENCE-TYPED, not presence-typed: the mere existence of
    # some comment resolving to a bot's login proves nothing about whether that
    # bot reviewed this diff. A bot is recorded as a participant only when an
    # observed comment's ``kind`` is one of the publish shapes that bot's registry
    # record declares in ``participation_evidence``, and — for a bot that
    # re-reviews by editing one persistent comment in place
    # (``participation_requires_update``) — only when that comment proves a review
    # of the MERGE CANDIDATE commit (``_reviewed_at_merge_candidate``), since a
    # comment reviewed against an EARLIER commit proves only that the bot reviewed
    # an earlier HEAD.
    #
    # A shape the bot additionally gates on a content marker
    # (``participation_evidence_markers``) credits only a comment carrying that marker,
    # and an ungated shape credits on the shape alone — see
    # ``_is_participation_evidence``.
    #
    # A bot declaring no evidence shape resolves fail-closed: it can never be
    # proven a participant. There is no bot-name literal here — the evidence
    # shapes, their content markers, and the update requirement are registry data.
    # Which bots published a REFUSAL in this fetch, read from the same predicate the
    # filing pre-filter uses (stage 2) so the participation loop and the refusal
    # accounting cannot disagree about what a refusal is. It is read here, before the
    # loop, because a refusal changes what participation evidence can PROVE: evidence
    # that cannot be placed at the merge candidate must not outrank the bot's own
    # statement that it will not review that candidate.
    refusing_bots: set[str] = set()
    for _refusal_comment in raw_comments:
        if _refusal_comment.get('resolved'):
            # A refusal in a RESOLVED thread is already answered: the filing pass skips
            # it, so it never reaches ``refused_bots``. Counting it here would deny
            # credit for a refusal nobody reports, which is a one-sided subtraction.
            continue
        _refusal_bot = bot_kind_for_author(_refusal_comment.get('author') or 'unknown')
        if _refusal_bot and _is_refusal_notice(str(_refusal_comment.get('body') or ''), _refusal_bot):
            refusing_bots.add(_refusal_bot)
    participated: dict[str, str] = {}
    stale_participation: dict[str, str] = {}
    # Bots holding an admitted FINISHED review of SOME commit on this pull request.
    # The test is the ONE reader, ``is_finished_review`` — a formal ``review_body``
    # record that names a commit (or a readable finished marker naming one), or a
    # summary whose coverage marker is readable, ``kind: reviewed`` and names a covered
    # commit.
    # This is the fact the done rule needs and ``stale_participation_bots`` cannot
    # carry: that set also contains marker-bearing comments which are NOT finished
    # reviews (an unreadable payload, a non-``reviewed`` kind, a marker naming no
    # commit), and a bot whose only artifact is one of those has NOT reviewed anything.
    # The head is deliberately not compared: a finished review of another commit is
    # exactly what the done rule consumes.
    finished_review: dict[str, str] = {}
    # The THIRD outcome: a currency-subject bot whose comment was ALREADY admissible
    # evidence — a declared publish shape carrying its content marker where one is
    # declared — while the merge candidate itself could not be read. It is neither credited
    # (nothing anchors the credit) nor stale (stale's remedy is "re-trigger the review",
    # which cannot fix a failed head read), so it is carried in its own disjoint set.
    undecidable_participation: dict[str, str] = {}
    # Currency records staged for the ``participation_requires_update`` comments credited
    # this fetch — written to the ledger after the loop. The NEXT fetch compares the
    # recorded SHA with the merge candidate; ``updated_at`` is stored as provenance and is
    # never a credit test (an edit credits nothing, because it says the bot touched its
    # comment, not which commit the comment reviews).
    currency_updates: dict[tuple[str, str], tuple[str, str]] = {}
    for _comment in raw_comments:
        _bot_kind = bot_kind_for_author(_comment.get('author') or 'unknown')
        if not _bot_kind:
            continue
        _requires_update = bot_registry.participation_requires_update(_bot_kind)
        # An already-credited bot is skipped only when its credit needed no currency
        # test. For a CURRENCY-SUBJECT bot every declared-publish-shape comment is
        # evaluated, credited or not: such a bot declares several publish shapes, and
        # short-circuiting at its first credit left every LATER comment unevaluated and
        # so unrecorded in the currency ledger. On the next fetch that unrecorded
        # comment had no ledger row, took the first-observation arm, and credited the
        # bot at whatever HEAD was resolvable — bypassing the very currency test the
        # first comment had just failed. Evaluating every one of them is what closes it.
        if _bot_kind in participated and not _requires_update:
            continue
        # A refusal is positive evidence the bot did NOT review, so it can never
        # be its own participation evidence — even though a refusal is published in
        # one of the bot's declared publish shapes. Without this exclusion a bot
        # that posted nothing but "review limit reached" would be credited as a
        # proven participant and satisfy the quorum on zero review coverage.
        #
        # A READABLE coverage marker NAMING A COMMIT outranks the skip: CodeRabbit
        # keeps its "Review limit reached" block in the summary comment AFTER a review
        # finishes (observed on PR 1912), so a marker-bearing summary is a finished
        # review whose own text also carries a later limit notice. Skipping the whole
        # comment as a refusal throws the marker away and hands the bot's finished
        # review to the same summarizer that never sees it. The marker names the
        # commit it covered, so it can only credit that head; a marker naming another
        # head is decided stale by the named-commit arm below. A marker naming NO
        # commit is not a finished review — the read :func:`is_finished_review` makes
        # — so it does not outrank the refusal.
        _body = str(_comment.get('body') or '')
        if _is_refusal_notice(_body, _bot_kind) and not review_coverage_names_commit(_body):
            continue
        # Admissibility — the declared publish SHAPE, plus the declared content marker
        # when the bot gates that shape on one. Evaluated BEFORE the currency test, so a
        # comment that is not a review artifact at all (a walkthrough posted before the
        # review completed) is neither credited nor reported stale, and stages no
        # currency-ledger row that a later edit would then be measured against.
        if not _is_participation_evidence(_comment, _bot_kind):
            continue
        _kind = _comment.get('kind') or 'inline'
        # THE ONE FINISHED-REVIEW READER. The producer, the post chokepoint and the
        # runbook lane all ask this predicate, so a formal review cannot be a review
        # at one site and not at another.
        if is_finished_review(_comment, _bot_kind):
            finished_review.setdefault(_bot_kind, _kind)
        # THE INLINE RULE, decided before every other arm. An inline comment is
        # credited only when the provider PLACES it (or the review it belongs to) at
        # the merge candidate, and a reply posted into an existing thread is never
        # participation evidence: it is the bot answering the thread's author, and it
        # post-dates the push without reviewing it. The provider reports both, so the
        # decision reads fields. The ledger arms never apply to inline comments: a
        # reply is not a review artifact at all, and an unplaced comment has no commit
        # to anchor a review of — which is exactly what produced the #515 false green.
        #
        # The rule is BOT-AGNOSTIC by design: it governs every bot that declares
        # ``inline`` evidence. Tightening the rule here does not alter which bots
        # publish inline evidence.
        if _kind == 'inline':
            if _comment.get('thread_reply') or _comment.get('reply_to_id'):
                # Never evidence. The record still names the bot as a publisher this
                # fetch, so it is reported stale rather than vanished: the remedy is a
                # re-review, which is exactly what a stale publish calls for.
                _named_verdict = False
            else:
                _named_verdict = _reported_commit_matches_candidate(_comment, reviewed_commit_sha)
        else:
            # The NAMED-COMMIT arm, read before the ledger arms and outranking them. A
            # comment whose own evidence names a commit is about THAT commit: current
            # when it is the merge candidate, stale when it is another, whatever the
            # comment's timestamps say. ``None`` is no verdict — the evidence names no
            # commit, or the merge candidate could not be read — and the ledger arms
            # then decide, including their fail-closed read of an unreadable head.
            _named_verdict = _evidence_named_verdict(_comment, reviewed_commit_sha) if _requires_update else None
        if _named_verdict is None:
            # A REFUSAL changes what a comment can prove. The bot is saying, in this
            # fetch, that it will not review the merge candidate; credited evidence that
            # cannot be placed AT that candidate must not outrank that statement, or a
            # bot that reviewed an older head and then refused the candidate resolves
            # ``participated`` (the PLAN-LB-26 false green). Placement comes from the
            # provider's reported ``commit_id`` on a per-review artifact, or from the
            # currency ledger for the persistent comment a re-reviewer EDITS in place.
            #
            # With no refusal observed, the fetch's own judgement stands unchanged: the
            # credit is the answer, and no statement exists for it to be weighed against.
            if _bot_kind in refusing_bots:
                _current = _reported_commit_matches_candidate(_comment, reviewed_commit_sha)
                if not _current and _requires_update and bot_registry.participation_evidence_marker(_bot_kind, _kind):
                    # The persistent comment a re-reviewer EDITS in place carries no
                    # commit of its own; the ledger is its only placement, and it is
                    # consulted here for that shape alone. An edit does not place it —
                    # only a recorded SHA equal to the merge candidate does.
                    _current = _reviewed_at_merge_candidate(
                        _comment,
                        currency_records,
                        _bot_kind,
                        reviewed_commit_sha,
                        merge_candidate_committed_at,
                        allow_first_observation=False,
                    )
            elif _requires_update:
                _current = _reviewed_at_merge_candidate(
                    _comment,
                    currency_records,
                    _bot_kind,
                    reviewed_commit_sha,
                    merge_candidate_committed_at,
                )
            else:
                _current = True
        else:
            _current = _named_verdict
        if not _current:
            # The comment was ALREADY admissible evidence — only the currency test
            # failed. Discarding it here is what collapsed a stale
            # review into ``absent``, and the two have OPPOSITE remedies: ``absent``
            # means the bot never engaged (escalate the non-participation), while a
            # stale publish means it engaged against an EARLIER commit (re-trigger a
            # re-review). Record the observation so the classifier can tell them
            # apart instead of inferring absence from a failed currency test.
            #
            # NOTHING is staged on this branch. A failing comment leaves its ledger row
            # exactly as it stood — unchanged if it had one, absent if it had none.
            # Staging here would stamp the current HEAD onto stale evidence, and the very
            # next fetch would read ``recorded_sha == merge_candidate_sha`` and credit the
            # comment this fetch just rejected.
            #
            # WHY the credit was withheld decides WHERE the observation goes. An
            # unreadable merge candidate is not evidence about the review at all — the
            # bot may well have reviewed this very commit — so reporting it as stale
            # would prescribe a re-review trigger for a failure a re-review cannot fix.
            # It is disclosed as UNDECIDABLE instead, in its own disjoint set.
            if not reviewed_commit_sha:
                undecidable_participation.setdefault(_bot_kind, _kind)
                continue
            stale_participation.setdefault(_bot_kind, _kind)
            continue
        # Credited. For a ``participation_requires_update`` bot, stage THIS comment's
        # currency record so the next fetch anchors on this credit's SHA and updated_at.
        # One row per PASSING (bot_kind, comment_id) — every evidence comment that passed,
        # not merely the one that happened to credit the bot first.
        #
        # ``reviewed_commit_sha`` is required non-empty to stage: a row whose SHA is the
        # empty string can never again equal a merge candidate, so writing one POISONS
        # the key — the comment is thereafter neither first-observed nor SHA-current and
        # only an edit could ever revive it. Under the fail-closed arms above an
        # unreadable head credits nothing anyway, so this guard is what keeps the ledger
        # free of rows that could not have been written by a real credit.
        if _requires_update and reviewed_commit_sha:
            currency_updates[(_bot_kind, str(_comment.get('id') or 'unknown'))] = (
                reviewed_commit_sha,
                str(_comment.get('updated_at') or ''),
            )
        # The FIRST passing comment's kind is the credited record's ``evidence_kind`` and
        # is never overwritten by a later pass, so the emitted record stays deterministic
        # however many of the bot's comments pass.
        participated.setdefault(_bot_kind, _kind)

    # REPLY-COVERED CREDIT — the one arm that credits a review the currency test placed
    # at an earlier commit. A bot that is stale after the loop, and whose own
    # ``no_unreviewed_commit`` reply is strictly newer than the merge-candidate commit,
    # has said that commit is reviewed; its review on record then counts. See
    # ``_stale_review_covered_by_reply`` for the ordering rule and its fail-closed
    # arms. A bot the reply does not cover stays in ``stale_participation``.
    #
    # It runs AFTER the loop and reads only ``stale_participation``, so it can lift a
    # bot out of that set and can never credit one the loop did not already find
    # admissible evidence for. It stages NO currency-ledger row: the credit is derived
    # from the reply on every fetch, so a HEAD that advances past the reply returns the
    # bot to stale by the same comparison, with no ledger state to unwind.
    #
    # The pass lifts a stale bot on EITHER ground it entered ``stale_participation``
    # on — a failed ledger test, or a comment whose own text names another commit.
    # The precedence is: the named-commit arm marks the COMMENT stale, and the bot's
    # own newer reply then credits the BOT. The comment still names the commit it
    # names; the reply is a later statement by the same bot that every commit on the
    # PR, the merge candidate included, is reviewed. Withholding the credit there
    # would leave the bot stale beside a reply that covers the head — the one stale
    # state a re-trigger cannot move, because the bot answers it with that same reply.
    # A stale bot with no covering reply stays stale and is re-triggered.
    reply_covered_participation: dict[str, str] = {}
    if reviewed_commit_sha:
        for _stale_bot, _stale_kind in stale_participation.items():
            if _stale_bot in participated:
                continue
            _reply_id = _stale_review_covered_by_reply(raw_comments, _stale_bot, merge_candidate_committed_at)
            if _reply_id:
                participated[_stale_bot] = _stale_kind
                reply_covered_participation[_stale_bot] = _reply_id

    # Persist the currency ledger for the NEXT fetch: for each
    # ``participation_requires_update`` comment credited above, record (merge-candidate
    # SHA, updated_at) — but only when it DIFFERS from the current ledger, so the file
    # accretes one row per distinct credit rather than one per fetch. Written AFTER the
    # loop has read ``currency_records``, so a comment observed for the first time takes
    # the first-observation arm on the run that observed it; on a LATER fetch the
    # recorded SHA is what the currency test compares against the merge candidate. The
    # updated_at rides along as the credit's provenance, not as a credit arm: an edit
    # that moves it credits nothing on its own. The PR HEAD SHA
    # (``reviewed_commit_sha``) was fetched up front, before the participation loop, so
    # it also serves as the ingestion stamp on every finding below.
    #
    # This is the SECOND read path of ``_recorded_currency_records`` and it is migrated
    # to the third state alongside the predicate: an :data:`INVALID_LEGACY_RECORD` value
    # is never equal to a staged ``(sha, updated_at)`` pair, so a pre-upgrade row is
    # SUPERSEDED by the first real credit rather than suppressing the append.
    _record_currency_records(
        plan_id,
        {k: v for k, v in currency_updates.items() if currency_records.get(k) != v},
    )

    stored_hashes: list[str] = []
    # The stored findings an in-place edit of their comment rewrote (pre-filter 6).
    updated_edited_hashes: list[str] = []
    # The subset of those whose finding was resolved and reopened because the body moved.
    reopened_edited_hashes: list[str] = []
    skipped_noise = 0
    skipped_duplicate = 0
    skipped_refusal = 0
    skipped_self_response = 0
    # comment_ids of workflow-authored comments carrying the batch signature without
    # the heading — reported, never filed (pre-filter 3b).
    emitter_bypass_ids: list[str] = []
    # One ``{comment_id, trigger}`` record per re-review trigger this workflow posted
    # — excluded by provenance, reported rather than folded into the noise count
    # (pre-filter 3c).
    own_trigger_exclusions: list[dict[str, str]] = []
    refused_set: set[str] = set()
    # Per refusing bot, the CAUSE of its refusal (size vs quota) — the orthogonal
    # axis to rate_limit_class's awaitability. ``size`` is sticky: a bot that emitted
    # both a size ceiling and a quota notice on this PR records ``size``, the more
    # actionable remedy (a smaller diff).
    refused_causes: dict[str, str] = {}
    # Per SIZE-refusing bot, the diff-size CAP its own notice stated. Populated only
    # from a ``size`` refusal — a quota notice names no diff ceiling — and left absent
    # when the notice states no figure, so an unknown cap stays unknown rather than
    # defaulting to one nobody observed.
    refused_size_caps: dict[str, str] = {}
    # One record per comment the ENUMERATIVE arm recognised — a refusal no earlier
    # arm could read. Kept as its own list rather than folded into ``refused_set``:
    # those two answer different questions, and collapsing them would lose exactly
    # the distinction between a refusal the stack READ and one it could only detect.
    unrecognised_refusal: list[dict[str, str]] = []
    # One record per bot whose notice the STRUCTURAL arm read while the bot's own
    # declared ``refusal_patterns`` did not — the one direction in which a
    # single-arm catch means the registry record has gone stale. The mirror
    # direction is not recorded: a registry-only match is what the registry arm is
    # load-bearing FOR (a size notice is invisible to the structural arm by
    # construction), so recording it would report the design as decay. Deduped on
    # ``(bot_kind, layer)`` because drift is a property of the BOT's declared
    # wording, not of each comment carrying it: a bot that posts the same drifted
    # notice five times has one stale record to fix, and five identical rows would
    # read as five problems.
    refusal_pattern_drift: list[dict[str, str]] = []
    _drift_seen: set[tuple[str, str]] = set()
    unclassified_set: set[str] = set()
    store_failures: list[str] = []

    thread_positions = _thread_positions(raw_comments)

    for _comment_index, comment in enumerate(raw_comments):
        # Pre-filter 1: already-resolved threads — skip (not a finding; the
        # thread owner already addressed the comment). A reviewer-bot comment
        # that post-dates the resolution, or that nothing places before it, falls
        # through and is filed below unless it only acknowledges the fix; so does
        # an edit of a bot's opening comment whose finding the store holds, which
        # the dedup stage turns into an update of that finding.
        if comment.get('resolved'):
            classification = _post_resolution_classification(comment, thread_positions[_comment_index])
            if not _resolved_comment_is_read(comment, classification, existing_comment_keys, stored_comment_hashes):
                skipped_noise += 1
                continue

        author = comment.get('author') or 'unknown'

        # Derive bot_kind from the comment author login (``coderabbitai`` ->
        # ``coderabbit``, ``sourcery-ai`` -> ``sourcery``); a human author resolves to
        # None. Computed BEFORE the noise pre-filter (so per-bot ignore patterns
        # apply) AND before the dedup check (so the cross-iteration guard can key
        # on (bot_kind, comment_id)).
        bot_kind = bot_kind_for_author(author)

        body = comment.get('body') or ''

        # Pre-filter 2: REFUSAL — the bot declined to review. This is a BRANCH, not
        # a drop-as-noise: the comment files no finding (a refusal is a signal
        # about the review, not feedback about the code, so it must never reach
        # operator triage), but the refusing bot is SURFACED in ``refused_bots`` so
        # the completeness / quorum layer classifies it into a refusal member —
        # by the bot's declared rate_limit_class by DEFAULT, displaced by the
        # per-refusal overrides review_completeness applies — rather than inferring
        # absence from silence. Checked BEFORE
        # the noise filter so a refusal can never be swallowed by a shared ignore
        # regex on its way past. An unregistered login's refusal is still
        # recognized structurally and skipped, but cannot be attributed to a bot.
        # This stage consults only the arms answerable at this position; the
        # enumerative arm runs after the noise filter (pre-filter 5).
        if _is_refusal_notice(body, bot_kind):
            skipped_refusal += 1
            if bot_kind:
                refused_set.add(bot_kind)
                # Classify the refusal's CAUSE (size vs quota) so the quorum layer can
                # name the remedy — a smaller diff vs backoff. ``size`` is sticky: once
                # a size ceiling is seen for this bot it wins over a later quota notice.
                cause = refusal_cause(body, bot_kind)
                if cause == REFUSAL_CAUSE_SIZE or bot_kind not in refused_causes:
                    refused_causes[bot_kind] = cause
                # A size refusal states the CAP it refused over; capture it from the
                # notice so the recorded coverage gap is auditable against the diff
                # that was actually refused. Kept on the same stickiness as the cause
                # (a size notice wins) and only ever SET from a size refusal — a quota
                # notice states no diff ceiling, so reading one from it would invent a
                # figure. An empty capture stays empty: unknown, never a default.
                if cause == REFUSAL_CAUSE_SIZE:
                    cap = refusal_size_cap(body, bot_kind)
                    if cap:
                        refused_size_caps[bot_kind] = cap
                # DRIFT: the STRUCTURAL arm read this notice while the bot's own
                # declared ``refusal_patterns`` did NOT. The refusal was still
                # caught, so nothing about the verdict changes; what changes is that
                # the catch is now known to rest on the shape-based last resort
                # ALONE: the registry record has gone stale against the bot's current
                # wording, and the next rewording may clear the structural shape too
                # and be filed as review feedback. That is invisible to the boolean,
                # which returns True either way — which is why the provenance seam
                # exists.
                #
                # The predicate is DIRECTIONAL — deliberately not "exactly one arm
                # fired". The mirror case, registry matched while the structural arm
                # did not, is the DESIGNED state for a whole class of refusals and
                # never decay: Sourcery's size notice ("your pull request is larger
                # than the review limit of …") is a COMPARISON, not an
                # "exceeded / reached / hit" statement, so it is invisible to the
                # structural arm BY CONSTRUCTION and its registry-only match is the
                # registry doing precisely the job it is load-bearing for. Reading
                # that as drift reported the architecture working as designed, which
                # is why the arm is named rather than counted.
                #
                # Scoped to a declared participation_evidence publish shape so the
                # signal is about an artifact the bot actually publishes when it
                # reviews; a body arriving in some other shape is not evidence its
                # review wording drifted.
                _drift_kind = comment.get('kind') or 'inline'
                if _drift_kind in bot_registry.participation_evidence(bot_kind):
                    _layers = refusal_layers(body, bot_kind)
                    if REFUSAL_LAYER_STRUCTURAL in _layers and REFUSAL_LAYER_REGISTRY not in _layers:
                        # The layer is named, never read positionally: the predicate
                        # above admits exactly one arm, so the recorded value cannot
                        # depend on the order ``refusal_layers`` happens to append in.
                        _key = (bot_kind, REFUSAL_LAYER_STRUCTURAL)
                        if _key not in _drift_seen:
                            _drift_seen.add(_key)
                            refusal_pattern_drift.append({'bot_kind': bot_kind, 'layer': REFUSAL_LAYER_STRUCTURAL})
            continue

        # Pre-filter 3: SELF-AUTHORED RESPONSE — the batched disposition comment
        # this workflow's own ``post_responses`` posted, keyed on the workflow
        # identity with the heading as the required secondary shape. Placed AFTER
        # the refusal branch (a refusal must never be swallowed by an earlier stage)
        # and BEFORE the noise filter, with its OWN counter rather than folding into
        # ``skipped_noise``: our own output is not acknowledgment noise. Without
        # this stage the reply is filed as a fresh pending finding, the pre-merge
        # barrier blocks on it, triage responds again, and the cycle never ends.
        if _is_self_authored_response(body, author, workflow_login):
            skipped_self_response += 1
            continue

        # Pre-filter 3b: EMITTER BYPASS — a workflow-authored comment carrying the
        # batch structural signature without the heading. Our own output, so it is
        # never filed as review feedback; but it was composed outside the emitter,
        # so it is REPORTED (counter + one ``(emitter-bypass)`` Q-Gate finding below)
        # rather than dropped silently.
        if _is_emitter_bypass(body, author, workflow_login):
            emitter_bypass_ids.append(str(comment.get('id') or 'unknown'))
            continue

        # Pre-filter 3c: OWN TRIGGER — a re-review trigger this workflow posted,
        # recognised by PROVENANCE (workflow identity AND a stripped body equal to a
        # registered trigger). Placed BEFORE the noise filter, which would otherwise
        # fold it into ``skipped_noise`` on body shape alone; it gets its own counter
        # and one record per exclusion naming the matched trigger, so the result says
        # how many were excluded and why. An exact-trigger body from any other author
        # (or under an unresolved identity) falls through to the noise filter, which
        # keeps its existing disposition; a body that merely quotes a trigger is
        # ingested.
        if _is_own_trigger_comment(body, author, workflow_login):
            own_trigger_exclusions.append({'comment_id': str(comment.get('id') or 'unknown'), 'trigger': body.strip()})
            continue

        # Pre-filter 4: obvious noise — the shared acknowledgment/automation
        # regexes plus, for a known reviewer bot, that bot's per-registry literal
        # ignore markers (a no-op review line, a learnings notice, a marketing footer).
        if _is_obvious_noise(body, bot_kind):
            skipped_noise += 1
            continue

        # Pre-filter 5: UNRECOGNISED REFUSAL — the enumerative arm. A refusal that
        # reached NEITHER arm consulted at pre-filter 2 still files no finding and
        # still denies participation credit; what it cannot do is name what the bot
        # said, because no arm could read it. Placed HERE, immediately after the
        # noise filter, and that position is the whole design: a bot's own declared
        # clean-review text is short and anchor-less, so running this arm before the
        # noise filter would read every clean review as a refusal.
        #
        # Counted into ``skipped_refusal`` — the same counter pre-filter 2 uses — so
        # ``expected_stored`` stays balanced and this branch cannot trip the
        # ``(producer-mismatch)`` Q-Gate. The record is emitted unconditionally: the
        # predicate itself requires a REGISTERED bot (an unresolvable bot_kind takes
        # its own non-firing branch), so ``bot_kind`` is necessarily truthy here and
        # a guard on it would be one that can never be false.
        if _is_unrecognised_refusal(body, bot_kind):
            skipped_refusal += 1
            unrecognised_refusal.append(
                {
                    'bot_kind': bot_kind,
                    'layer': REFUSAL_LAYER_ENUMERATIVE,
                    # The withheld text, so the decision is auditable rather than a
                    # bare count — and so the phrasing to file is in the record.
                    'excerpt': body.strip()[:_UNRECOGNISED_REFUSAL_EXCERPT_CHARS],
                    # The mechanism that closes the gap, carried rather than described.
                    'registry_file': f'automatic-review/standards/{bot_kind}.md',
                    'registry_field': 'refusal_patterns',
                    'remedy': (
                        f'Add the excerpt phrasing to refusal_patterns in '
                        f'automatic-review/standards/{bot_kind}.md; the next fetch then '
                        f'recognises this body through the registry arm instead of here.'
                    ),
                }
            )
            continue

        kind = comment.get('kind') or 'inline'
        thread_id = comment.get('thread_id') or ''
        path = comment.get('path') or None
        line = comment.get('line') or None
        comment_id = comment.get('id') or 'unknown'

        # Participation classification (warn-but-ingest, NOT a filter). A comment
        # whose bot_kind falls outside required ∪ optional is still stored — the
        # bot is merely recorded as unclassified so the caller can surface the
        # configuration gap. This is deliberately NOT a `continue`: dropping the
        # comment would make a configuration omission silently destroy real review
        # signal, precisely when the operator had not yet considered that bot.
        if bot_kind and bot_kind not in classified_bots:
            unclassified_set.add(bot_kind)

        # Pre-filter 6: cross-iteration dedup keyed on
        # (bot_kind, comment_id, edit_term) for ALL bot kinds, thread-bearing and
        # thread_id-less alike. A comment already staged in a prior iteration MUST NOT
        # re-surface as a new pending finding when HEAD advances. Dropping the earlier
        # ``not thread_id`` restriction closes the same phantom loop for
        # thread-bearing bot comments, and pairing the id with bot_kind avoids a
        # collision between two distinct bots reusing a numeric comment id.
        #
        # THE EDIT TERM is the third term, and it is what makes the identity answer
        # "is this the same INFORMATION?" rather than merely "is this the same COMMENT?".
        # A bot that re-reviews by editing its one persistent comment in place keeps the
        # same ``comment_id`` forever: under the two-term key, an edit that replaced a
        # clean Guide with a real finding was dropped as a duplicate while the currency
        # test credited the bot as participating — so the reviewer read present and
        # clean, and its actual feedback never became a finding. An unchanged re-fetch
        # still dedupes, because an unchanged comment carries an unchanged term.
        #
        # AN EDIT UPDATES the stored finding rather than filing a second one beside it:
        # the comment is the same, so the finding is the same. ``update_finding_text``
        # rewrites it in place, and whether the edit reopens it is decided by whether the
        # BODY moved. A pending finding takes the latest body, the new edit term and the
        # current ``reviewed_commit_sha``, and carries the new text into triage. A
        # resolved finding whose body CHANGED takes the same three and is reset to
        # pending — its disposition answered text the bot has since replaced, so the new
        # content is triaged as content no disposition covered. A resolved finding whose
        # body is IDENTICAL (a re-post, or an edit that moved only the edit term) keeps
        # its resolution, its stored text and its ``reviewed_commit_sha``, and records
        # only the new edit term. The anchor stays with a kept disposition because
        # phase-6-finalize 7c searches the commits after it for a ``fixed`` finding's
        # inline-fix commit. Filing a new finding per edit put every edit of a bot's
        # persistent summary back in front of the merge gate as a fresh pending finding,
        # identical body or not. The update is counted in ``count_updated_edited``
        # (a reopen is also named in ``reopened_edited_hash_ids``), never in
        # ``count_stored``, and drops out of ``expected_stored`` beside the other
        # non-stores.
        #
        # A PRE-UPGRADE row carries no edit term at all, so it can match no three-term
        # key. It dedupes on the two-term key against ANY edit term instead — otherwise
        # the first fetch after this widening landed would re-file a PR's entire comment
        # history once, which is a worse outcome than the defect being fixed.
        edit_term = _comment_edit_term(comment)
        if (bot_kind or '', comment_id) in legacy_comment_keys:
            skipped_duplicate += 1
            continue
        if (bot_kind or '', comment_id, edit_term) in existing_comment_keys:
            skipped_duplicate += 1
            continue
        edited_hash = stored_comment_hashes.get((bot_kind or '', comment_id))

        # Build a stable, deterministic title that disambiguates same-author
        # comments on the same file. Only trusted, producer-built structured
        # metadata goes in ``detail``; the untrusted comment body is quarantined
        # under ``raw_input.{body}`` so the top-level triage read surface never
        # sees un-validated free-text.
        location_suffix = f' @ {path}:{line}' if path and line else ''
        title = f'PR #{pr_number} {kind} comment by {author}{location_suffix} ({comment_id})'

        detail_lines = [
            f'pr_number: {pr_number}',
            f'kind: {kind}',
            f'author: {author}',
            f'thread_id: {thread_id}',
            f'comment_id: {comment_id}',
            # The third dedup term, stamped so ``_existing_pr_comment_keys`` can
            # reconstruct the full identity from the store. Without it the widened key
            # would be write-only: every stored finding would read back as a
            # pre-upgrade row and the dedup would silently fall back to two terms.
            f'edit_term: {edit_term}',
        ]
        if path:
            detail_lines.append(f'path: {path}')
        if line:
            detail_lines.append(f'line: {line}')
        detail = '\n'.join(detail_lines)

        # The same comment, edited in place since its finding was stored: rewrite that
        # finding's text, reopening it when a resolved finding's body changed. See the
        # edit-term note above.
        if edited_hash:
            update_result = update_finding_text(
                plan_id,
                edited_hash,
                detail=detail,
                raw_input={'body': body},
                reviewed_commit_sha=reviewed_commit_sha or None,
            )
            if update_result.get('status') == 'success':
                updated_edited_hashes.append(edited_hash)
                if update_result.get('outcome') == 'reopened':
                    reopened_edited_hashes.append(edited_hash)
            else:
                store_failures.append(comment_id)
            continue

        # ``line`` may be 0 from the GraphQL fallback for review-body /
        # issue-comment kinds — pass None in that case to keep the finding
        # record clean.
        line_arg: int | None = None
        if isinstance(line, int) and line > 0:
            line_arg = line

        add_result = add_finding(
            plan_id=plan_id,
            finding_type='pr-comment',
            title=title,
            detail=detail,
            file_path=path or None,
            line=line_arg,
            author=author,
            kind=kind,
            reviewed_commit_sha=reviewed_commit_sha or None,
            bot_kind=bot_kind,
            raw_input={'body': body},
        )
        if add_result.get('status') == 'success':
            stored_hashes.append(add_result.get('hash_id', ''))
        else:
            store_failures.append(comment_id)

    # Deny participation credit to a bot whose EVERY publish-shape comment was an
    # unrecognised refusal. Computed HERE, at assembly, from ``raw_comments`` — the
    # participation loop above is deliberately left unmodified.
    #
    # The all-quantifier is the whole point, and it mirrors the proven-set
    # subtraction already applied to ``stale_participation_bots`` below: a bot that
    # ALSO published a genuine review really did review this diff, so it keeps its
    # credit and the unrecognised refusal stays a diagnostic. Only a bot whose every
    # piece of admissible evidence was a refusal nobody could read loses the credit
    # — which is the defect being fixed, where such a bot reported as one that
    # reviewed and found nothing.
    #
    # The comment set is restricted to the comments ``_is_participation_evidence``
    # admits — the bot's DECLARED publish shapes, and the declared content marker on a
    # shape the bot gates on one — so the quantifier ranges over exactly the comments
    # that could have granted the credit in the first place. A bot with no such comment
    # is not swept up: the empty set would make ``all()`` vacuously true, so a non-empty
    # evidence set is required.
    #
    # NOISE IS EXCLUDED FIRST, and that is a position precondition rather than a
    # refinement. ``_is_unrecognised_refusal`` is the enumerative arm, whose contract
    # places it AFTER the noise filter — its own defence-in-depth branch reproduces
    # only ``bot_registry.ignore_patterns``, one of the four arms ``_is_obvious_noise``
    # applies. Sweeping ``raw_comments`` unfiltered therefore ran the arm at a position
    # it does not hold at: a short, anchor-less noise comment from a registered bot
    # reads as an unrecognised refusal, and a bot whose every publish-shape comment was
    # such noise would lose its participation credit. That contradicts
    # ``automatic-review/SKILL.md`` item 1 — a bot that posted only noise is still
    # credited, because the evidence is computed before noise filtering. Excluding
    # noise here restores the arm to its documented position: the evidence set becomes
    # empty for a noise-only bot, the non-empty guard above declines to sweep it, and
    # the credit stands.
    unrecognised_only_bots: set[str] = set()
    for _credited_bot in participated:
        _evidence_comments = [
            _c
            for _c in raw_comments
            if bot_kind_for_author(_c.get('author') or 'unknown') == _credited_bot
            and _is_participation_evidence(_c, _credited_bot)
            and not _is_obvious_noise(str(_c.get('body') or ''), _credited_bot)
        ]
        if _evidence_comments and all(
            _is_unrecognised_refusal(str(_c.get('body') or ''), _credited_bot) for _c in _evidence_comments
        ):
            unrecognised_only_bots.add(_credited_bot)

    count_stored = len(stored_hashes)
    count_updated_edited = len(updated_edited_hashes)
    skipped_emitter_bypass = len(emitter_bypass_ids)
    skipped_own_trigger = len(own_trigger_exclusions)
    # The credited set as emitted: bots whose every publish-shape comment was an
    # unrecognised refusal are subtracted (see ``unrecognised_only_bots`` above).
    credited_bots = [bot for bot in sorted(participated) if bot not in unrecognised_only_bots]
    # Which zero a pass that filed nothing is — derived from the sets computed above.
    # A comment that survived every filter (stored now, already stored earlier, or
    # rejected by the store) means the pass found something, so the verdict is then
    # not applicable rather than a zero.
    stored_zero_state = _stored_zero_state(
        count_stored + count_updated_edited + skipped_duplicate + len(store_failures),
        fetch_complete=fetch_complete,
        head_resolved=bool(reviewed_commit_sha),
        refusal_count=skipped_refusal,
        credited_count=len(credited_bots),
    )
    # Duplicates skipped by the cross-iteration guard, findings an in-place edit
    # updated, refusals surfaced through ``refused_bots``, self-authored responses,
    # reported emitter bypasses, and reported own triggers are all legitimate
    # non-stores, so they drop out of expected_stored alongside the noise skips —
    # otherwise every deduped comment, every edited one, every surfaced refusal, and
    # every correctly-excluded workflow comment would spuriously trip the
    # producer-mismatch Q-Gate. An unclassified bot's comments are NOT subtracted:
    # under the warn-but-ingest rule they are stored like any other, so they belong
    # in expected_stored.
    expected_stored = (
        count_fetched
        - skipped_noise
        - skipped_duplicate
        - count_updated_edited
        - skipped_refusal
        - skipped_self_response
        - skipped_emitter_bypass
        - skipped_own_trigger
    )

    # Measure the diff ONLY when a size refusal was actually seen. A recorded cap
    # without the size that hit it is a claim the reader must take on trust, so the
    # measurement is what turns the gap from asserted into auditable — but it is a
    # provider round-trip, so it is gated on the rare branch that needs it rather
    # than paid on every fetch. An unmeasurable diff stays '' (UNKNOWN), never 0.
    #
    # Gated on the CAUSE, never on ``refused_size_caps``. Those two come apart exactly
    # where the measurement matters most: a size refusal whose notice states no figure
    # extracts no cap, so gating on the cap would leave the operator with NEITHER
    # number in the one case the feature exists to prevent — an unquantified gap.
    saw_size_refusal = any(cause == REFUSAL_CAUSE_SIZE for cause in refused_causes.values())
    measured_diff_size = measure_diff_size(args.pr_number) if saw_size_refusal else ''

    qgate_hash: str | None = None
    qgate_persist_failure: dict[str, str] | None = None
    if count_stored != expected_stored:
        # Producer-side mismatch — surfaced as a Q-Gate finding so the LLM
        # picks it up in the standard query path. Phase ``5-execute`` is the
        # canonical phase for execution-time producer issues.
        mismatch_detail = (
            f'count_fetched={count_fetched}, '
            f'count_skipped_noise={skipped_noise}, '
            f'count_skipped_duplicate={skipped_duplicate}, '
            f'count_updated_edited={count_updated_edited}, '
            f'count_skipped_refusal={skipped_refusal}, '
            f'count_skipped_self_response={skipped_self_response}, '
            f'count_skipped_emitter_bypass={skipped_emitter_bypass}, '
            f'count_skipped_own_trigger={skipped_own_trigger}, '
            f'count_stored={count_stored}, '
            f'expected_stored={expected_stored}, '
            f'failed_comment_ids={store_failures}'
        )
        mismatch_title = f'(producer-mismatch) github_pr fetch_findings PR #{pr_number}'
        # The mismatch finding's whole purpose is to report that findings were
        # lost — a rejected persist would lose it in turn, so
        # ``add_qgate_finding_checked`` surfaces the rejection on the returned
        # tuple instead of leaving it inferable only from ``hash_id``. The
        # enclosing status stays ``success``: the fetch itself succeeded, and
        # the persist failure travels as its own field.
        qgate_hash, qgate_persist_failure = add_qgate_finding_checked(
            plan_id=plan_id,
            phase='5-execute',
            source='qgate',
            finding_type='pr-comment',
            title=mismatch_title,
            detail=mismatch_detail,
        )

    # Termination guarantee — state-free. Every turn of the respond → re-fetch
    # cycle leaves one permanent self-response comment on the PR, so the PR's own
    # comment list is the iteration counter: no new state store, no new config
    # key. At the bound the exhaustion is REPORTED as a Q-Gate finding requiring
    # an operator decision, never passed silently — the same checked-persist
    # contract the ``(producer-mismatch)`` finding above uses, so a rejected
    # persist cannot lose the report.
    #
    # The counter is the CURRENT cycle's trailing run, not the cumulative
    # ``skipped_self_response`` over the PR's whole history: this fetch is
    # ``unresolved_only=False``, so the cumulative figure includes every
    # already-converged cycle and would report a loop on any PR that simply
    # completed three normal triage rounds. ``skipped_self_response`` remains the
    # honest total of what the filter dropped (it must, for ``expected_stored``);
    # only the loop predicate reads the narrower signal.
    current_cycle_self_response = _current_cycle_self_response_count(raw_comments, workflow_login)
    self_response_loop_detected = current_cycle_self_response >= _SELF_RESPONSE_LOOP_BOUND
    loop_hash: str | None = None
    loop_persist_failure: dict[str, str] | None = None
    if self_response_loop_detected:
        loop_hash, loop_persist_failure = add_qgate_finding_checked(
            plan_id=plan_id,
            phase='5-execute',
            source='qgate',
            finding_type='pr-comment',
            title=f'(self-response-loop) github_pr fetch_findings PR #{pr_number}',
            detail=(
                f'count_self_response_current_cycle={current_cycle_self_response} reached '
                f'_SELF_RESPONSE_LOOP_BOUND={_SELF_RESPONSE_LOOP_BOUND} on PR #{pr_number} '
                f"(count_skipped_self_response={skipped_self_response} over the PR's full history). "
                'The respond -> re-fetch cycle is not converging: every pass leaves another '
                'self-authored response comment on the PR, with no reviewer activity in between. '
                'Operator decision required.'
            ),
        )

    # Emitter-bypass REPORT — the detection the identity re-key must not lose. One
    # finding per fetch naming every bypassing comment, through the same
    # checked-persist contract as the two findings above, so a rejected persist
    # surfaces instead of silently losing the report.
    bypass_hash: str | None = None
    bypass_persist_failure: dict[str, str] | None = None
    if emitter_bypass_ids:
        bypass_hash, bypass_persist_failure = add_qgate_finding_checked(
            plan_id=plan_id,
            phase='5-execute',
            source='qgate',
            finding_type='pr-comment',
            title=f'(emitter-bypass) github_pr fetch_findings PR #{pr_number}',
            detail=(
                f'{skipped_emitter_bypass} comment(s) authored by the workflow identity carry the batched '
                f'response structure ({_BATCHED_SECTION_PREFIX!r}) without opening with '
                f'{_SELF_RESPONSE_HEADING!r}: comment_ids={emitter_bypass_ids}. Such a comment was composed '
                'outside post_responses. It is not filed as review feedback; transmit dispositions through '
                'github_pr post_responses instead of composing the body by hand.'
            ),
        )

    result: dict[str, Any] = {
        'status': 'success',
        'operation': 'fetch_findings',
        'provider': 'github',
        'pr_number': pr_number,
        'plan_id': plan_id,
        # Coverage of the fetch itself. ``fetch_complete`` is True only when every
        # connection of the provider fetch was read to its end; ``capped_connections``
        # names each connection that was not, with its observed count against its cap.
        'fetch_complete': fetch_complete,
        'capped_connections': capped_connections,
        'count_fetched': count_fetched,
        'count_skipped_noise': skipped_noise,
        'count_skipped_duplicate': skipped_duplicate,
        # Stored findings whose comment was edited in place since it was filed: their
        # text was rewritten, and a resolved one whose body changed was reopened (also
        # named in reopened_edited_hash_ids). Not counted in count_stored.
        'count_updated_edited': count_updated_edited,
        'updated_edited_hash_ids': updated_edited_hashes,
        'reopened_edited_hash_ids': reopened_edited_hashes,
        'count_skipped_refusal': skipped_refusal,
        'count_skipped_self_response': skipped_self_response,
        'count_skipped_emitter_bypass': skipped_emitter_bypass,
        'emitter_bypass_hash_id': bypass_hash,
        # Re-review triggers this workflow posted, excluded by provenance: the count,
        # and one ``{comment_id, trigger}`` record per exclusion naming the matched
        # registered trigger — so the result says how many and why.
        'count_skipped_own_trigger': skipped_own_trigger,
        'own_trigger_exclusions': own_trigger_exclusions,
        # How the workflow identity stood for this fetch. ``unresolved`` means the
        # self-response stage ran on the heading-only fallback, and the emitter-bypass
        # and own-trigger stages could not run (a workflow-authored trigger kept its
        # noise disposition) — a disclosed degradation, never a silent one.
        # ``not_needed`` means no comment carried a transmission shape or a
        # registered trigger, so no stage asked for it.
        'workflow_identity': workflow_identity,
        'count_self_response_current_cycle': current_cycle_self_response,
        'self_response_loop_detected': self_response_loop_detected,
        'self_response_loop_hash_id': loop_hash,
        'count_stored': count_stored,
        # Which zero a zero-stored pass is: ``unreachable`` / ``covered_clean`` /
        # ``no_coverage``, or ``not_applicable`` when a comment survived the filters.
        # ``unreachable`` outranks the other two, so a refusal, an incomplete fetch or
        # an unreadable merge candidate can never be reported as covered and clean.
        'stored_zero_state': stored_zero_state,
        'stored_zero_state_source': ZERO_STATE_SOURCE_LOCAL,
        # Bots whose every publish-shape comment was an unrecognised refusal are
        # subtracted here — the same shape as the stale-participation subtraction
        # below. A bot with any genuine review keeps its credit.
        'participated_bots': [{'bot_kind': bot, 'evidence_kind': participated[bot]} for bot in credited_bots],
        # DISCLOSURE AND DONE-RULE INPUT: bots holding an admitted FINISHED review of
        # some commit on this pull request. Independent of the credit: a review of
        # another head (stale), or one the reply-covered arm credited, is still a
        # finished review. The consumers that apply the done rule key on THIS list,
        # never on ``stale_participation_bots[]``, because that set also carries
        # marker-bearing comments that are not finished reviews.
        'finished_review_bots': [
            {'bot_kind': bot, 'evidence_kind': finished_review[bot]} for bot in sorted(finished_review)
        ],
        # The proven set is SUBTRACTED before emitting: a bot with one stale comment
        # and one fresh one is a participant, not a stale publisher. Without the
        # subtraction the same bot would appear in both sets and the classifier's
        # branch order would be doing work the producer should have settled.
        'stale_participation_bots': [
            {'bot_kind': bot, 'evidence_kind': stale_participation[bot]}
            for bot in sorted(stale_participation)
            if bot not in participated
        ],
        # Which credited bots owe their credit to the REPLY-COVERED arm rather than to
        # the currency test: a review placed at an earlier commit, counted because the
        # bot's own no-unreviewed-commit reply is newer than the merge-candidate commit.
        # Each is ALSO in ``participated_bots`` — this list adds the reason and the
        # reply it rests on, it is not a fourth participation set. A bot subtracted
        # from the credited set is subtracted here too.
        'reply_covered_participation_bots': [
            {
                'bot_kind': bot,
                'evidence_kind': participated[bot],
                'reply_comment_id': reply_covered_participation[bot],
            }
            for bot in sorted(reply_covered_participation)
            if bot in credited_bots
        ],
        # DISCLOSURE ONLY: the credited append-per-review bots none of whose reviews
        # was submitted against the merge candidate. Each is ALSO in
        # ``participated_bots`` and stays there — no set and no verdict reads this
        # list. Empty on an unreadable merge candidate, so empty is not "all current".
        'reviewed_other_commit_bots': _reviews_at_another_commit(raw_comments, credited_bots, reviewed_commit_sha),
        # Whether the merge candidate could be READ at all. It reports the read, and
        # nothing else: ``fetch_pr_head_sha`` returns '' on every failure path, so a
        # false here is "the head is unresolvable", never a verdict about any bot that
        # an operator could act on. The bots it affects travel in their own set below
        # rather than being folded into either existing one — which is what keeps the
        # unreadable case legible instead of actionable-looking.
        'merge_candidate_sha_resolved': bool(reviewed_commit_sha),
        # The commit that read returned: the head of the pull request, or '' when
        # it could not be read. The merge gate compares it with the local head its
        # other checks use, so a pull request that moved is not merged unchecked.
        'merge_candidate_sha': reviewed_commit_sha or '',
        # The THIRD, DISJOINT outcome — same record shape as the two sets above, and
        # subtracted against the proven set for the same reason. Disjointness from
        # ``stale_participation_bots`` is structural rather than enforced here: the head
        # read is per-FETCH, so a fetch either resolved the merge candidate (nothing can
        # be undecidable) or did not (nothing can be stale).
        #
        # ⚠ ``review_completeness``'s taxonomy has no member for this state, so the
        # classifier does not route on it. Widening the classifier is a plan of its
        # own; this field is the prerequisite it needs, and the gap is REPORTED here
        # rather than left to be discovered as an unreachable branch.
        #
        # ONE consumer does read it: the ``no_unreviewed_commit`` recovery in
        # ``automatic-review`` maps a bot named here to the review-on-record state
        # ``undecidable`` (``github_re_review.REVIEW_ON_RECORD_UNDECIDABLE``), which
        # resolves ``unmeasured``. Without that read the bot is in neither of the two
        # lists above and would be taken for one with no review on record at all.
        'undecidable_participation_bots': [
            {'bot_kind': bot, 'evidence_kind': undecidable_participation[bot]}
            for bot in sorted(undecidable_participation)
            if bot not in participated
        ],
        'refused_bots': sorted(refused_set),
        # The ENUMERATIVE arm's records — reported ALONGSIDE refused_bots, never
        # folded into it. A recognised refusal produces an empty list here, and an
        # unrecognised one names no bot in refused_bots; the two states are what the
        # split exists to keep apart. Each record carries the mechanism that closes
        # the gap (registry_file / registry_field / remedy), so the remedy ships
        # with the finding rather than as prose elsewhere.
        'unrecognised_refusal': unrecognised_refusal,
        # One record per bot whose notice the STRUCTURAL arm read while the bot's own
        # declared refusal_patterns did NOT — {bot_kind, layer}, where ``layer`` is
        # therefore always ``structural_fallback``. That is the actionable direction
        # and the only one recorded: the bot's declared refusal_patterns no longer
        # match its own wording, so the catch now rests on shape alone. A
        # registry-only match is NOT recorded — it is the registry arm doing the job
        # it is load-bearing for, not decay. Diagnostic only — it changes no verdict
        # and gates nothing.
        'refusal_pattern_drift': refusal_pattern_drift,
        # The orthogonal CAUSE axis for each refusing bot — {bot_kind, cause} with
        # cause in {size, quota}. Distinct from rate_limit_class's awaitability: it
        # names the remedy (a smaller diff vs backoff). Forwarded to
        # ``review_completeness check --refused-causes``.
        'refused_causes': [{'bot_kind': bot, 'cause': refused_causes[bot]} for bot in sorted(refused_causes)],
        # The CAP each SIZE-refusing bot's own notice stated — {bot_kind, cap}, sparse.
        # A bot is absent here when it refused for quota, or when its size notice
        # stated no figure; an absent entry is an UNKNOWN cap the consumer reports as
        # such, never a zero and never a default. Forwarded to
        # ``review_completeness check --refusal-size-caps``, which reports it alongside
        # the cause so a recorded gap can be reconciled against the real diff size.
        'refused_size_caps': [{'bot_kind': bot, 'cap': refused_size_caps[bot]} for bot in sorted(refused_size_caps)],
        # The OTHER half of an auditable gap: how big the refused diff actually was.
        # Measured only when a size refusal was seen (see above) — one cheap metadata
        # call on a path that fires rarely, and none at all on the common path — and
        # left '' when the read fails or no size refusal occurred. Its unit rides
        # inside the value because it is NOT the reviewer's unit; see
        # ``_github_pr.measure_diff_size``.
        'measured_diff_size': measured_diff_size,
        'unclassified_bots': sorted(unclassified_set),
        'stored_hash_ids': stored_hashes,
        'producer_mismatch_hash_id': qgate_hash,
    }
    if qgate_persist_failure is not None:
        result['qgate_persist_failed'] = True
        result['qgate_persist_failure'] = qgate_persist_failure
    if loop_persist_failure is not None:
        result['self_response_loop_persist_failed'] = True
        result['self_response_loop_persist_failure'] = loop_persist_failure
    if bypass_persist_failure is not None:
        result['emitter_bypass_persist_failed'] = True
        result['emitter_bypass_persist_failure'] = bypass_persist_failure
    return result


# ============================================================================
# BOT_COMPLETION SUBCOMMAND (read a named bot's check-run completion state)
# ============================================================================

# Check states gh reports for an in-flight (not-yet-concluded) check-run. A check
# whose state is none of these — and whose bucket is not 'pending' — has reached a
# terminal conclusion (SUCCESS / FAILURE / …), so the bot's review pass is done.
_IN_PROGRESS_CHECK_STATES = frozenset({'IN_PROGRESS', 'QUEUED', 'PENDING', 'WAITING', 'REQUESTED'})


#: Seconds between two reads of the check-run when ``--wait-seconds`` is supplied
#: and the caller named no interval of its own.
_BOT_COMPLETION_DEFAULT_INTERVAL_SECONDS = 15

#: Seconds a single ``run_gh`` read may take — passed to the provider read
#: below; one read may start on the deadline check and still run this long.
_BOT_COMPLETION_READ_TIMEOUT_SECONDS = 60

#: Serialisation margin reserved after the last read returns, so the verb can
#: build and print its TOON envelope before the call ends.
_BOT_COMPLETION_SERIALISATION_MARGIN_SECONDS = 30

#: Margin a single ``bot_completion`` call holds below the foreground window:
#: a full read plus the serialisation margin, so the deadline clears the
#: window by a read and the TOON envelope still serialises inside it.
_BOT_COMPLETION_WAIT_MARGIN_SECONDS = (
    _BOT_COMPLETION_READ_TIMEOUT_SECONDS + _BOT_COMPLETION_SERIALISATION_MARGIN_SECONDS
)

#: Smallest foreground window any target reports — OpenCode reports its 120 s
#: ceiling as the window. An unreadable seam fails closed to this window rather
#: than assuming a ceiling-sized window.
_SMALLEST_FOREGROUND_WINDOW_SECONDS = 120


def _resolve_foreground_window() -> int | None:
    """Resolve the active target's foreground window via the runtime seam.

    Reads the same ``harness bash-timeout-ceiling`` op ``ci_complete_precondition``
    and ``_cmd_client_build`` resolve, taking ``foreground_window_seconds``
    beside ``ceiling_seconds``. Any non-success read, a missing/unparseable
    window, a non-positive window or a window above its own ceiling establishes
    no window (``None``); the caller fails closed to the smallest target window.
    """
    try:
        parsed = parse_toon(platform_runtime._runtime_for_target().harness_bash_timeout_ceiling())
        if parsed.get('status') != 'success':
            return None
        ceiling_raw = parsed.get('ceiling_seconds')
        window_raw = parsed.get('foreground_window_seconds')
        ceiling = int(ceiling_raw) if ceiling_raw is not None else None
        window = int(window_raw) if window_raw is not None else None
    except Exception:
        return None
    if window is None or window <= 0:
        return None
    if ceiling is not None and window > ceiling:
        return None
    return window


#: The active target's foreground window; ``None`` when the seam could not
#: establish one (unreadable, error, missing or ``no-op``).
HARNESS_FOREGROUND_WINDOW_SECONDS: int | None = _resolve_foreground_window()


def _bot_completion_window_seconds() -> int:
    """The foreground window the whole call is budgeted against (smallest target if unknown)."""
    window = HARNESS_FOREGROUND_WINDOW_SECONDS
    if window is None:
        window = _SMALLEST_FOREGROUND_WINDOW_SECONDS
    return window


def _bot_completion_wait_hold() -> int:
    """The poll deadline from the call's start, one read and serialisation below the window.

    Derived from the active target's foreground window minus the read-and-
    serialisation margin, so the hold plus a last started read and the TOON
    serialisation fit inside the window. The deadline is measured from before
    the ``gh auth status`` check, so authentication time is consumed inside the
    window; each read is capped to the call budget that remains. An
    unestablished window fails closed to the bound the smallest target window
    can hold; a window too small to hold even the margin yields a zero hold —
    one read per call, never a negative bound. A caller with a longer budget
    re-issues the call (``plan-marshall/standards/waiting.md`` § "The inner
    ceiling must margin-clear the outer one").
    """
    return max(0, _bot_completion_window_seconds() - _BOT_COMPLETION_WAIT_MARGIN_SECONDS)


def _bot_completion_call_budget() -> int:
    """Wall-clock seconds the whole call may spend before envelope serialisation.

    The foreground window minus the serialisation margin covers authentication,
    every poll read and every pause between them; each read's timeout is capped
    to the remaining budget so the call ends inside the window.
    """
    return max(0, _bot_completion_window_seconds() - _BOT_COMPLETION_SERIALISATION_MARGIN_SECONDS)


def cmd_bot_completion(args, *, sleep=time.sleep, clock=time.monotonic):
    """Read the named bot's most-recent check-run completion state for the PR HEAD.

    Pure provider read — no triage, no LLM. Given ``--pr-number`` and
    ``--bot-kind``, it resolves the bot's ``completion_check_name`` from the
    registry, then queries the PR's checks and reports whether that check is
    still running or has concluded — so the ``automatic-review`` wait step can
    await a slow bot instead of racing a fixed buffer.

    Returns ``{status, in_progress, completed}``:

    - ``completed: true`` — the named check exists AND has a terminal conclusion.
    - ``in_progress: true`` — the named check exists AND is still running/queued.
    - A bot whose registry ``completion_check_name`` is empty/absent (declares no
      completion check-run) yields status ``no_check_name`` with both flags
      ``false`` — the caller falls back to the ``review_bot_buffer_seconds`` wait.
    - A check name absent from the PR's checks (not posted yet, or no checks at
      all) yields status ``not_found`` with both flags ``false`` — the caller
      keeps polling within its bound.

    **Bounded wait (``--wait-seconds``).** Without the flag the verb reads once and
    returns, exactly as above. With it, the verb re-reads the check-run every
    ``--interval-seconds`` until the check completes or the bound lapses, and the
    result additionally carries ``timed_out`` and ``waited_seconds``. The bound is
    clamped to the verb's per-call hold (:func:`_bot_completion_wait_hold`),
    derived from the active target's foreground window minus the read-and-
    serialisation margin, so the bounded wait plus its last read and TOON
    serialisation fit inside the window it is issued through. The call clock
    starts BEFORE the ``gh auth status`` check, and every read's timeout is
    capped to the remaining call budget (:func:`_bot_completion_call_budget`),
    so authentication plus the poll stay inside the window. A caller with a
    longer budget re-issues the call. Three results end the wait at once, because
    waiting cannot change them: ``no_check_name`` (there is no check to observe),
    ``unconfigured``, and a read that failed or whose output could not be parsed
    (``status: error``, with both flags absent — an unreadable check is never
    reported as completed). ``not_found`` does NOT end it — the check may simply
    not be posted yet.

    ``timed_out: true`` says only that the bound lapsed before the check concluded.
    It is a bound, not a verdict: the accompanying ``in_progress`` / ``completed``
    flags still report the last state actually read.

    Fail-loud: returns a typed ``unconfigured`` status when GitHub is not
    authenticated.

    Args:
        args: Parsed CLI arguments (``pr_number``, ``bot_kind``, optional
            ``wait_seconds`` / ``interval_seconds``).
        sleep: The pause between two reads. Injectable so a test waits no real time.
        clock: The monotonic clock the bound is measured on. Injectable together
            with ``sleep`` so a test can advance time deterministically.
    """
    pr_number: int = args.pr_number
    bot_kind: str = getattr(args, 'bot_kind', '') or ''
    check_name: str = bot_registry.completion_check_name(bot_kind)
    wait_seconds = getattr(args, 'wait_seconds', None)
    waiting = wait_seconds is not None

    def _with_wait_fields(result: dict[str, Any], *, timed_out: bool, waited: float) -> dict[str, Any]:
        if waiting:
            result['timed_out'] = timed_out
            result['waited_seconds'] = int(waited)
        return result

    started = clock() if waiting else 0.0
    is_auth, auth_err = _github.check_auth()
    if not is_auth:
        elapsed = clock() - started if waiting else 0.0
        return _with_wait_fields(_unconfigured_result('bot_completion', auth_err), timed_out=False, waited=elapsed)

    # A bot with no completion check-run has an empty registry marker. Report
    # neither flag so the caller does not spin polling a check that never appears
    # — it falls back to the review_bot_buffer_seconds wait instead.
    if not check_name:
        elapsed = clock() - started if waiting else 0.0
        return _with_wait_fields(
            {
                'status': 'no_check_name',
                'operation': 'bot_completion',
                'provider': 'github',
                'pr_number': pr_number,
                'bot_kind': bot_kind,
                'check_name': '',
                'in_progress': False,
                'completed': False,
            },
            timed_out=False,
            waited=elapsed,
        )

    if not waiting:
        return _read_bot_completion(pr_number, bot_kind, check_name)

    bound = min(max(int(wait_seconds), 0), _bot_completion_wait_hold())
    interval = max(int(getattr(args, 'interval_seconds', None) or _BOT_COMPLETION_DEFAULT_INTERVAL_SECONDS), 1)
    wait_deadline = started + bound
    call_deadline = started + _bot_completion_call_budget()
    while True:
        remaining_call = call_deadline - clock()
        if remaining_call <= 0:
            # The foreground budget was exhausted (e.g. by a slow auth check)
            # before another read could start; report the timeout without
            # starting a read the window cannot hold.
            exhausted = {
                'status': 'error',
                'operation': 'bot_completion',
                'provider': 'github',
                'pr_number': pr_number,
                'bot_kind': bot_kind,
                'check_name': check_name,
                'in_progress': False,
                'completed': False,
                'error': 'foreground window exhausted before check-run read',
            }
            return _with_wait_fields(exhausted, timed_out=True, waited=clock() - started)
        read_timeout = min(_BOT_COMPLETION_READ_TIMEOUT_SECONDS, max(1, int(remaining_call)))
        result = _read_bot_completion(pr_number, bot_kind, check_name, timeout=read_timeout)
        waited = clock() - started
        # A completed check is the awaited terminal state; a failed or unparseable
        # read is one that further reads cannot be expected to improve.
        if result.get('completed') or result.get('status') == 'error':
            return _with_wait_fields(result, timed_out=False, waited=waited)
        remaining = wait_deadline - clock()
        if remaining <= 0:
            return _with_wait_fields(result, timed_out=True, waited=waited)
        sleep(min(interval, remaining))


#: What ``gh pr checks`` writes to stderr, beside a non-zero exit and empty stdout,
#: for a PR that has no checks at all. Compared lower-cased.
_GH_NO_CHECKS_REPORTED = 'no checks reported'


def _read_bot_completion(
    pr_number: int,
    bot_kind: str,
    check_name: str,
    *,
    timeout: int = _BOT_COMPLETION_READ_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Read ``check_name``'s state on the PR ONCE and report it.

    The single provider read behind :func:`cmd_bot_completion`, which calls it once
    for a plain read and repeatedly under ``--wait-seconds``. ``check_name`` is
    non-empty: the markerless-bot case is settled by the caller before any read.
    ``timeout`` is the ``run_gh`` timeout: the wait loop caps it to the call
    budget remaining inside the foreground window.

    A read that could not be made — a non-zero exit with no output that is not gh's
    own "no checks reported" answer — and output that could not be parsed both
    return ``status: error``, never ``not_found``: ``not_found`` is reserved for a
    read that succeeded and did not list the check.
    """
    rc, stdout, stderr = _github.run_gh(
        ['pr', 'checks', str(pr_number), '--json', 'name,state,bucket'],
        timeout=timeout,
    )

    # gh emits the JSON array whenever checks exist (regardless of the rollup
    # exit code it also sets for pending/failing checks), and empty output when
    # the PR has no checks at all. Parse whatever JSON is present; empty output
    # leaves the check list empty, so the named check resolves to ``not_found``.
    checks: list = []
    stdout_stripped = stdout.strip()
    # Empty output has two causes that must not share a status. A PR with no checks
    # exits non-zero and SAYS so; any other non-zero exit with nothing on stdout is
    # a read that failed. Reporting that one as ``not_found`` would read "the check
    # is not posted yet" out of a read that observed nothing, and a bounded wait
    # would then run out on it.
    if not stdout_stripped and rc != 0 and _GH_NO_CHECKS_REPORTED not in stderr.lower():
        return make_error(
            f'could not read gh pr checks (exit {rc}): {stderr.strip()[:100]}',
            code=ErrorCode.FETCH_FAILURE,
        )
    if stdout_stripped:
        try:
            parsed = json.loads(stdout_stripped)
        except json.JSONDecodeError:
            return make_error(
                f'could not parse gh pr checks output: {stdout_stripped[:100]}',
                code=ErrorCode.FETCH_FAILURE,
            )
        if isinstance(parsed, list):
            checks = parsed

    matched = next(
        (c for c in checks if isinstance(c, dict) and c.get('name') == check_name),
        None,
    )
    if matched is None:
        return {
            'status': 'not_found',
            'operation': 'bot_completion',
            'provider': 'github',
            'pr_number': pr_number,
            'bot_kind': bot_kind,
            'check_name': check_name,
            'in_progress': False,
            'completed': False,
        }

    state = (matched.get('state') or '').upper()
    bucket = (matched.get('bucket') or '').lower()
    in_progress = bucket == 'pending' or state in _IN_PROGRESS_CHECK_STATES
    completed = not in_progress
    return {
        'status': state.lower() or bucket or 'unknown',
        'operation': 'bot_completion',
        'provider': 'github',
        'pr_number': pr_number,
        'bot_kind': bot_kind,
        'check_name': check_name,
        'in_progress': in_progress,
        'completed': completed,
    }


# ============================================================================
# PULL_REQUEST_RUNS SUBCOMMAND (the PR-wide not_triggered observable)
# ============================================================================


def cmd_pull_request_runs(args):
    """Report whether any ``pull_request``-event workflow run exists for the PR.

    Pure provider read — files no finding, triages nothing. The PR-WIDE observable
    behind the ``not_triggered`` participation state: when no ``pull_request`` run
    exists, nothing ever ran on account of this PR, so no bot could have published
    and a required bot's silence says nothing about that bot. The remedy is to
    trigger the review, which is the opposite of the remedy for ``absent`` (a bot
    that was asked and did not answer).

    Two states that MUST NOT be collapsed:

    - A ``pull_request`` run that EXISTS and concluded ``skipped`` — the workflow
      was triggered and declined to do work. The bot WAS asked, so this is
      ``not_triggered: false``.
    - NO ``pull_request`` run at all — nothing was ever triggered. This is the
      only ``not_triggered: true`` case.

    ``mergeable_state`` is never read, returned, or branched on: it is an
    asynchronously-computed mergeability signal, and a participation state keyed on
    it would depend on when the question happened to be asked.

    The body is the shared ``github_ops.pull_request_runs_result`` — the same one
    the ``ci checks pull-request-runs`` abstraction verb calls — so the two entry
    points cannot drift into different answers. It is reached by attribute access
    at call time (``_github.<name>``) rather than defined here and imported back,
    which would close an import cycle since this module imports ``github_ops``.
    Its typed ``unconfigured`` fail-loud guard is inherited unchanged.
    """
    return _github.pull_request_runs_result(args.pr_number)


# ============================================================================
# POST_RESPONSES SUBCOMMAND (apply triaged dispositions back to the PR)
# ============================================================================


def _build_batched_response_body(entries: list[tuple[str, str]]) -> str:
    """Render the single batched PR comment carrying every thread-less disposition.

    Args:
        entries: ``(comment_id, reply_body)`` pairs in finding order. A pair whose
            ``comment_id`` is empty is still rendered — the disposition must be
            transmitted even when its source anchor is unrecoverable.

    Returns:
        One markdown body with a heading and one anchored section per entry.

    The heading is ``_SELF_RESPONSE_HEADING`` — the SAME constant
    ``_is_self_authored_response`` recognizes on the fetch side — and every section
    opens with ``_BATCHED_SECTION_PREFIX`` — the SAME constant ``_is_emitter_bypass``
    recognizes — so neither emitted shape can drift from the shape that excludes it
    on re-fetch.
    """
    parts = [_SELF_RESPONSE_HEADING, '']
    for comment_id, reply_body in entries:
        anchor = f'`{comment_id}`' if comment_id else '_(unrecorded)_'
        parts.append(f'{_BATCHED_SECTION_PREFIX} {anchor}')
        parts.append('')
        parts.append(reply_body)
        parts.append('')
    return '\n'.join(parts).rstrip() + '\n'


# Why a ``fixed`` disposition is held back, one value per row of
# ``deferred_until_commit``. Every value is a reason the reply is NOT sent yet; none
# is a failure of the run, so none of them moves ``status`` to ``partial``.
DEFERRED_NO_FIX_COMMIT = 'no_fix_commit'
DEFERRED_PR_HEAD_UNREADABLE = 'pr_head_unreadable'
DEFERRED_NOT_ON_PR_HEAD = 'fix_commit_not_on_pr_head'
DEFERRED_ANCESTRY_UNREADABLE = 'fix_commit_ancestry_unreadable'
# The fix commit is on the pull request head, but the head's CI has not passed. A
# reviewer told "fixed" is pointed at the head, so the reply waits until that head is
# shown to work: no conclusion yet (``pending``, or ``none`` when no check has
# registered at the head), a failed conclusion, or a conclusion that could not be read.
DEFERRED_PR_HEAD_CI_PENDING = 'pr_head_ci_pending'
DEFERRED_PR_HEAD_CI_FAILED = 'pr_head_ci_failed'
DEFERRED_PR_HEAD_CI_UNREADABLE = 'pr_head_ci_unreadable'

# The overall CI conclusions ``github_ops._fetch_pr_overall_ci_status`` reports that
# release a reply, and those that hold it as not yet concluded. ``none`` is no check
# registered at the head yet — no verdict, so it waits like ``pending``.
_PR_HEAD_CI_PASSED = 'success'
_PR_HEAD_CI_FAILED = 'failure'
_PR_HEAD_CI_NOT_CONCLUDED = frozenset({'pending', 'none'})

# The compare states that say the first commit is reachable from the second: the
# second is ahead of it, or the two are the same commit.
_COMPARE_STATES_REACHABLE = frozenset({'ahead', 'identical'})
# The compare states that say it is not.
_COMPARE_STATES_UNREACHABLE = frozenset({'behind', 'diverged'})

# How many characters of the fix commit the transmitted reply carries.
_SHORT_COMMIT_LENGTH = 7


def _fix_commit_reaches_pr_head(commit_sha: str, pr_head_sha: str) -> bool | None:
    """Whether ``commit_sha`` is an ancestor of (or is) the pull request head.

    Asked of the provider, not of the local clone: the question is whether the fix
    is on the pull request the reviewer sees, and a commit that exists only locally
    is not. One ``compare`` read, ``commit_sha`` as the base and ``pr_head_sha`` as
    the head.

    Returns ``True`` when the head is ahead of the commit or identical to it,
    ``False`` when it is behind or the two have diverged, and ``None`` when the
    read failed or reported a state outside those four. ``None`` is not a verdict:
    a commit the provider does not know (not pushed, or rewritten away) fails the
    read, and so does an outage, and the two cannot be told apart from here.
    """
    rc, stdout, _stderr = _github.run_gh(
        ['api', f'repos/{{owner}}/{{repo}}/compare/{commit_sha}...{pr_head_sha}', '--jq', '.status']
    )
    if rc != 0:
        return None
    state = stdout.strip().strip('"').lower()
    if state in _COMPARE_STATES_REACHABLE:
        return True
    if state in _COMPARE_STATES_UNREACHABLE:
        return False
    return None


def _fix_commit_hold_reason(fix_commit_sha: str, pr_head_sha: str, reachable: dict[str, bool | None]) -> str:
    """Return why a ``fixed`` reply is held on its fix commit, or ``''`` when the commit check passes.

    The commit check passes only when the finding carries a fix commit AND that
    commit reaches the pull request head. Every other state holds the reply, and each
    has its own reason so the row says which fact is missing. ``reachable`` caches the
    provider read per commit for the duration of one call. A reply that passes this
    check is still held on the head's CI (:func:`_pr_head_ci_hold_reason`).
    """
    if not fix_commit_sha:
        return DEFERRED_NO_FIX_COMMIT
    if not pr_head_sha:
        return DEFERRED_PR_HEAD_UNREADABLE
    if fix_commit_sha not in reachable:
        reachable[fix_commit_sha] = _fix_commit_reaches_pr_head(fix_commit_sha, pr_head_sha)
    verdict = reachable[fix_commit_sha]
    if verdict is None:
        return DEFERRED_ANCESTRY_UNREADABLE
    return '' if verdict else DEFERRED_NOT_ON_PR_HEAD


def _pr_head_ci_hold_reason(pr_number: int) -> str:
    """Return why the pull request head's CI holds a ``fixed`` reply, or ``''`` when it passed.

    Asked once per ``post_responses`` call, and only after a stamped ``fixed`` reply
    has passed the ancestry check: the fix is on the head, and the remaining question
    is whether that head works. The read is the shared overall-CI read
    (``github_ops._fetch_pr_overall_ci_status``), reached by attribute access so a
    test's patch of ``github_ops`` is honoured.

    Only ``success`` releases the reply. ``pending`` and ``none`` (no check has
    registered at the head yet) hold it as :data:`DEFERRED_PR_HEAD_CI_PENDING`,
    ``failure`` as :data:`DEFERRED_PR_HEAD_CI_FAILED`. A read that failed — and any
    conclusion outside those four — holds it as :data:`DEFERRED_PR_HEAD_CI_UNREADABLE`:
    a conclusion nobody could read is not a pass.
    """
    ok, overall = _github._fetch_pr_overall_ci_status(pr_number)
    if not ok:
        return DEFERRED_PR_HEAD_CI_UNREADABLE
    if overall == _PR_HEAD_CI_PASSED:
        return ''
    if overall == _PR_HEAD_CI_FAILED:
        return DEFERRED_PR_HEAD_CI_FAILED
    if overall in _PR_HEAD_CI_NOT_CONCLUDED:
        return DEFERRED_PR_HEAD_CI_PENDING
    return DEFERRED_PR_HEAD_CI_UNREADABLE


def _reply_with_fix_commit(reply_body: str, fix_commit_sha: str) -> str:
    """Return the stored reply with the short fix commit id added on its own line."""
    return f'{reply_body.rstrip()}\n\nFix commit: {fix_commit_sha[:_SHORT_COMMIT_LENGTH]}'


def cmd_post_responses(args):
    """RESPOND verb: apply already-decided triage dispositions back to the PR.

    Reads every ``pr-comment`` finding whose ``resolution`` is a terminal triage
    disposition (``_RESPONDABLE_RESOLUTIONS``) **and whose recorded ``pr_number``
    is the PR being responded to** — keyed by each finding's own ``hash_id``
    (never positional pairing) — and transmits it through a three-way
    disposition. This verb makes NO triage decision; it only transmits decisions
    the triage pass already recorded.

    The findings store is plan-scoped, not PR-scoped, so the ``pr_number`` gate
    is what keeps a multi-PR plan's dispositions from cross-delivering. A row
    owned by another PR, or one whose ``pr_number`` was never recorded, is
    reported in ``skipped`` (reason ``belongs_to_pr_<n>`` /
    ``pr_number_unrecorded``) — visibly deferred, never silently dropped and
    never misdelivered.

    The routing predicate is the finding's **kind** — its thread-BEARING-ness,
    recorded in the detail block by ``cmd_fetch_findings`` — never the mere
    presence of an extractable ``thread_id``:

    1. **No ``resolution_detail``** — recorded in ``skipped`` with reason
       ``no_resolution_detail``. There is genuinely nothing to transmit.
    2. **Genuinely threadless kind** (``review_body`` / ``issue_comment``, see
       ``_THREADLESS_KINDS``) — collected across the whole loop and transmitted
       as ONE batched PR-level comment, each section anchored on its source
       ``comment_id``. Recorded in ``responded`` with ``transmit_mode:
       batched_issue_comment`` and ``resolved_on_provider: false`` — an issue
       comment has no resolvable thread, and reporting ``true`` would be a false
       signal. Batching is deliberate: ``review_body`` findings from every bot
       are thread-less, so a per-finding comment would spam the PR.
    3. **Thread-bearing kind** (``inline``, and any unrecognised or unrecorded
       kind) — thread-reply carrying the disposition, then resolve-thread.
       Recorded in ``responded`` with ``transmit_mode: thread_reply`` and
       ``resolved_on_provider: true``.

    A thread-bearing finding whose ``thread_id`` is empty or whose thread reply
    fails is **undeliverable, not threadless**: it lands in ``untransmitted``
    with a reason naming the missing or unusable thread and the run reports
    ``status: partial``. It is NEVER re-routed into the batch — a silent
    downgrade would report a disposition as delivered while the reviewer's own
    thread stays unanswered and unresolved.

    Every disposition that had something to say but could not be delivered — a
    missing thread on a thread-bearing finding, a failed thread-reply, a failed
    resolve-thread, or a failed batched post — lands in ``untransmitted`` and
    drives ``count_untransmitted`` and a top-level ``status`` of ``partial``.
    Nothing is folded into a generic skip and nothing is masked by an
    unconditional ``success``.

    **A ``fixed`` disposition is held until its fix commit is on the pull
    request and the head's CI has passed.** Triage records ``fixed`` when the fix is
    decided, before it is a commit. Such a finding is transmitted only when it
    carries a ``fix_commit_sha`` stamp (``manage-findings stamp-fix-commit``), the
    provider reports that commit as an ancestor of, or identical to, the pull
    request head, AND the overall CI conclusion of that head is ``success``. The CI
    conclusion is read once per call (``github_ops._fetch_pr_overall_ci_status``),
    and only when at least one stamped ``fixed`` reply passed the ancestry check.
    Until all three hold the finding is listed in ``deferred_until_commit`` with the
    reason — ``no_fix_commit``, ``pr_head_unreadable``,
    ``fix_commit_not_on_pr_head``, ``fix_commit_ancestry_unreadable``,
    ``pr_head_ci_pending`` (no conclusion yet, or no check registered at the head),
    ``pr_head_ci_failed`` or ``pr_head_ci_unreadable`` — and gets no reply, no
    resolve call and no ``responded`` marker, so every later pass looks at it again.
    A held finding is not a failure: it does not count as untransmitted and does not
    make the run ``partial``. Once released, the transmitted reply is the stored
    ``resolution_detail`` with the short commit id added, and a thread-bearing
    finding's thread is resolved in the same call. The predicate reads the stamp
    alone, so a fix a task produced and an inline fix are held and released the same
    way. The other four dispositions are transmitted at once.

    **``--send-unstamped-fixed`` lifts the hold for a finding with no stamp, and is
    the only bypass.** The hold is the default. A caller that runs no later respond
    pass passes the flag (``args.send_unstamped_fixed``); a ``fixed`` finding that
    carries no ``fix_commit_sha`` is then transmitted in this pass like the other
    four dispositions, with the stored ``resolution_detail`` unchanged and no
    ``Fix commit:`` line, instead of being listed with ``no_fix_commit``. The flag
    changes nothing for a finding that does carry a stamp: its commit is still
    checked against the pull request head, the head's CI is still read, it is still
    held on every other reason, and its reply still carries the commit id when it is
    released.

    **Idempotent across rounds, keyed on (finding, disposition).** The findings
    store is plan-scoped and persists between passes, and terminality
    (``_RESPONDABLE_RESOLUTIONS``) is the SELECTION criterion — a terminal finding
    re-qualifies on every pass. So after a reply is transmitted its finding is
    stamped with the ``responded`` marker (``mark_finding_responded``) in the same
    unit of work as the send, and a later pass skips any finding already carrying
    it (recorded in ``skipped`` with reason ``already responded``). Consequently
    ``count_responded`` reports only the dispositions transmitted THIS round, never
    a standing re-count of every terminal finding. A disposition that genuinely
    CHANGED between rounds is re-transmitted: ``manage-findings resolve`` clears the
    marker whenever it changes a finding's resolution or reply body, so the guard
    is a per-``(finding, disposition)`` key, not a blanket suppression.

    Fail-loud: returns a typed ``unconfigured`` status when GitHub is not
    authenticated, and the store's own ``findings_store_unresolved`` refusal when
    the plan directory is absent from the resolved root — never an empty finding
    list, which would report a clean "nothing to transmit" for a store that was
    never opened. A resolved store holding no ``pr-comment`` finding still returns
    the ordinary success with zero counts.
    """
    from _findings_core import (
        FIX_COMMIT_FIELD,
        FIX_TASK_FIELD,
        FIXED_RESOLUTION,
        mark_finding_responded,
        query_findings,
    )

    pr_number: int = args.pr_number
    plan_id: str = args.plan_id
    # Read defensively: in-process callers hand this handler a namespace that
    # carries only the two required attributes.
    send_unstamped_fixed: bool = bool(getattr(args, 'send_unstamped_fixed', False))

    is_auth, auth_err = _github.check_auth()
    if not is_auth:
        return _unconfigured_result('post_responses', auth_err)

    # An UNREACHED store is returned as the store's own refusal, never reduced to an
    # empty finding list: an empty list here reports "every disposition transmitted,
    # nothing untransmitted" for a store that was never opened. A store that resolved
    # and simply holds no pr-comment finding still yields the genuine empty list below.
    findings_payload = _read_pr_comment_findings(query_findings, plan_id)
    if findings_payload.get('status') == 'error':
        return findings_payload
    findings = findings_payload.get('findings') or []

    responded: list[dict[str, str]] = []
    skipped: list[dict[str, str]] = []
    untransmitted: list[dict[str, str]] = []
    # Thread-less dispositions accumulate here and go out in ONE batched comment
    # after the loop: (hash_id, comment_id, reply_body).
    batch: list[tuple[str, str, str]] = []
    # ``fixed`` dispositions held back until their fix commit is on the pull request.
    deferred: list[dict[str, str]] = []
    # The pull request head, read at most once and only when a stamped ``fixed``
    # finding needs it; ``None`` means not read yet, ``''`` means the read failed.
    pr_head_sha: str | None = None
    # One provider read per distinct fix commit.
    reachable: dict[str, bool | None] = {}
    # Why the pull request head's CI holds a reply, read at most once and only when a
    # stamped ``fixed`` reply has passed the ancestry check; ``None`` means not read
    # yet, ``''`` means the head's CI passed.
    pr_head_ci_hold: str | None = None

    for finding in findings:
        hash_id = finding.get('hash_id', '')
        if finding.get('resolution') not in _RESPONDABLE_RESOLUTIONS:
            continue

        # Transmit only what belongs to THIS PR. The findings store is
        # plan-scoped, not PR-scoped, so a plan that gathered findings across
        # several PRs (a review-debt sweep, a multi-PR triage) holds rows owned
        # by PRs other than the one being responded to. Without this gate every
        # threadless row lands in the batched comment on whichever PR happens to
        # be passed, misdelivering other PRs' dispositions while the return still
        # reports count_untransmitted: 0 — a confidently green report for a
        # partly-misdelivered action.
        #
        # Thread-bearing rows are filtered too, even though a thread_id is a
        # global GraphQL node id that would reach its own PR regardless: the
        # caller loops once per PR, so an unfiltered pass would re-reply to and
        # re-resolve every other PR's threads on every iteration.
        finding_pr = _detail_field(finding.get('detail'), _PR_NUMBER_DETAIL)
        if finding_pr != str(pr_number):
            # Fail closed on an unattributable row rather than defaulting it to
            # the current PR: an unrecorded pr_number is precisely the case that
            # cannot be shown to belong here. It is recorded in `skipped`, so it
            # is visibly deferred rather than silently dropped or misdelivered.
            reason = 'pr_number_unrecorded' if not finding_pr else f'belongs_to_pr_{finding_pr}'
            skipped.append({'hash_id': hash_id, 'reason': reason})
            continue

        # Idempotency across rounds: a finding carrying the `responded` marker had
        # its reply transmitted on a prior pass, so skip it rather than re-post the
        # same disposition. Terminality (`_RESPONDABLE_RESOLUTIONS`) is the
        # SELECTION criterion here, never an exclusion — a terminal finding stays
        # eligible on every pass — so this explicit per-finding marker is what makes
        # the pass idempotent. `resolve_finding` CLEARS the marker when the
        # disposition changes, so a genuinely re-decided disposition re-qualifies
        # below: the guard is keyed on (finding, disposition), not a blanket
        # suppression. The marker is set in the same unit of work that sends the
        # reply (below), so a crash between send and mark leaves the finding
        # eligible for a safe retry rather than silently dropped.
        if finding.get('responded'):
            skipped.append({'hash_id': hash_id, 'reason': 'already responded'})
            continue

        reply_body = finding.get('resolution_detail') or ''
        if not reply_body:
            skipped.append({'hash_id': hash_id, 'reason': 'no_resolution_detail'})
            continue

        # Hold a ``fixed`` reply until the fix is on the pull request. Triage
        # records ``fixed`` when it decides the fix, which is before the fix is a
        # commit; telling the reviewer "fixed" and resolving the thread at that
        # point points them at code that is not there. The predicate reads the
        # stamp only, so a fix a task produced and a fix applied inline are held
        # alike. A held finding gets no reply and no resolve call, carries no
        # ``responded`` marker, and is therefore looked at again on every pass.
        #
        # ``--send-unstamped-fixed`` lifts the hold for one state only: a ``fixed``
        # finding that carries NO stamp. A caller with no later respond pass sets it,
        # because nothing would ever release that reply. Such a finding skips this
        # block and is routed below with its stored reply unchanged — there is no
        # commit to name. A finding that DOES carry a stamp takes the block whatever
        # the flag says: its commit is still checked against the pull request head.
        #
        # A stamped reply that passed the ancestry check is held once more until the
        # head's CI has passed: "fixed" points the reviewer at the head, so the head
        # has to be shown to work first. The CI conclusion is read once per call.
        if finding.get('resolution') == FIXED_RESOLUTION:
            fix_commit_sha = str(finding.get(FIX_COMMIT_FIELD) or '').strip().lower()
            if fix_commit_sha or not send_unstamped_fixed:
                if fix_commit_sha and pr_head_sha is None:
                    pr_head_sha = str(_github.fetch_pr_head_sha(pr_number) or '').strip().lower()
                hold_reason = _fix_commit_hold_reason(fix_commit_sha, pr_head_sha or '', reachable)
                if not hold_reason:
                    if pr_head_ci_hold is None:
                        pr_head_ci_hold = _pr_head_ci_hold_reason(pr_number)
                    hold_reason = pr_head_ci_hold
                if hold_reason:
                    fix_task_number = finding.get(FIX_TASK_FIELD)
                    deferred.append(
                        {
                            'hash_id': hash_id,
                            'reason': hold_reason,
                            'fix_commit_sha': fix_commit_sha,
                            'fix_task_number': '' if fix_task_number is None else str(fix_task_number),
                        }
                    )
                    continue
                reply_body = _reply_with_fix_commit(reply_body, fix_commit_sha)

        detail = finding.get('detail')
        kind = _detail_field(detail, _KIND_DETAIL)

        # Disposition 2 — genuinely threadless kind: the ONLY path into the
        # batch. Admission is decided by the kind alone, so a thread-bearing
        # finding can never reach the batch by losing its thread_id.
        if kind in _THREADLESS_KINDS:
            batch.append((hash_id, _detail_field(detail, _COMMENT_ID_DETAIL), reply_body))
            continue

        # Disposition 3 — thread-bearing kind (inline, or an unrecognised kind
        # that must not be assumed threadless). Its disposition belongs in the
        # reviewer's own thread; without a usable thread it is undeliverable and
        # is reported as such, never downgraded into the batch.
        thread_id = _detail_field(detail, _THREAD_ID_DETAIL)
        if not thread_id:
            untransmitted.append(
                {
                    'hash_id': hash_id,
                    'reason': (
                        f'thread-bearing finding (kind: {kind or "unrecorded"}) has no thread_id — '
                        'its in-thread reply is undeliverable and is not batched'
                    ),
                }
            )
            continue

        # Reply carrying the recorded disposition, then resolve — keyed by this
        # finding's own thread_id (relational, not positional).
        rc, _data, err = _github.run_graphql(THREAD_REPLY_MUTATION, {'threadId': thread_id, 'body': reply_body})
        if rc != 0:
            untransmitted.append({'hash_id': hash_id, 'reason': f'thread-reply failed: {err}'})
            continue
        rc2, _data2, err2 = _github.run_graphql(RESOLVE_THREAD_MUTATION, {'threadId': thread_id})
        if rc2 != 0:
            untransmitted.append({'hash_id': hash_id, 'reason': f'resolve-thread failed: {err2}'})
            continue
        responded.append(
            {
                'hash_id': hash_id,
                'thread_id': thread_id,
                'transmit_mode': 'thread_reply',
                'resolved_on_provider': True,
            }
        )
        # Stamp the idempotency marker in the SAME unit of work that transmitted
        # the reply, so a subsequent pass over this unchanged disposition skips it.
        mark_finding_responded(plan_id, hash_id)

    if batch:
        body = _build_batched_response_body([(comment_id, text) for _hash, comment_id, text in batch])
        post_result = _github.post_pr_comment(pr_number, body)
        if post_result.get('status') == 'success':
            for hash_id, comment_id, _text in batch:
                responded.append(
                    {
                        'hash_id': hash_id,
                        'comment_id': comment_id,
                        'transmit_mode': 'batched_issue_comment',
                        'resolved_on_provider': False,
                    }
                )
                # The batched post IS the send for these dispositions; stamp each
                # marker now that it succeeded, so a later pass skips them.
                mark_finding_responded(plan_id, hash_id)
        else:
            # The single post carries the WHOLE batch — one failure means every
            # disposition in it is untransmitted.
            reason = f'batched-comment post failed: {post_result.get("detail") or post_result.get("message") or ""}'
            for hash_id, _comment_id, _text in batch:
                untransmitted.append({'hash_id': hash_id, 'reason': reason})

    return {
        'status': 'partial' if untransmitted else 'success',
        'operation': 'post_responses',
        'provider': 'github',
        'pr_number': pr_number,
        'plan_id': plan_id,
        'count_responded': len(responded),
        'count_skipped': len(skipped),
        'count_untransmitted': len(untransmitted),
        'count_deferred_until_commit': len(deferred),
        'responded': responded,
        'skipped': skipped,
        'untransmitted': untransmitted,
        'deferred_until_commit': deferred,
    }


# ============================================================================
# MAIN
# ============================================================================


def _router_plan_id_value(argv: list) -> str | None:
    """Return the first ``--plan-id`` value in ``argv``, or ``None``.

    Reads both ``--plan-id VALUE`` and ``--plan-id=VALUE`` spellings. Used to
    recover the router-consumed value when a verb declares its own required
    ``--plan-id`` after the verb (``fetch_findings``, ``post_responses``):
    the router strips the pre-verb occurrence for worktree resolution, leaving
    the subparser reporting it missing. Re-injecting the recovered value makes
    the router position accepted consistently.
    """
    i = 0
    while i < len(argv):
        token = argv[i]
        if token == '--plan-id':
            if i + 1 < len(argv) and not str(argv[i + 1]).startswith('-'):
                return str(argv[i + 1])
            return None
        if isinstance(token, str) and token.startswith('--plan-id='):
            value = token.split('=', 1)[1]
            return value or None
        i += 1
    return None


# Verbs that declare their own required ``--plan-id`` after the verb. When the
# router consumed a pre-verb ``--plan-id`` and the remaining argv carries one
# of these verbs without its own ``--plan-id``, the consumed value is
# re-injected so the router position is accepted. This surface declares a
# required `--plan-id` only on `fetch_findings` and `post_responses` — the
# `reply` / `thread-reply` / `comment` body consumers live on the `ci` surface
# (`ci_base.BODY_CONSUMER_VERBS`), so no additional verb applies here.
_BODY_CONSUMER_VERBS = frozenset({'fetch_findings', 'post_responses'})


def main():
    """Main entry point."""
    # Consume top-level --plan-id / --project-dir before argparse runs,
    # matching the pattern used by ci.py. Two-state contract: --plan-id
    # auto-resolves via manage-status; --project-dir is the explicit
    # override; both together is a hard error. Resolved cwd is forwarded
    # to every gh subprocess via run_cli's process-global default.
    _argv = sys.argv[1:]
    router_plan_id = _router_plan_id_value(_argv)
    project_dir, remaining = extract_routing_args(_argv)
    # Forward the router-consumed ``--plan-id`` to verbs that declare their
    # own: a pre-verb ``--plan-id`` was swallowed for worktree resolution and
    # the subparser would otherwise report it missing even though the caller
    # supplied it.
    if (
        router_plan_id is not None
        and not any(isinstance(t, str) and (t == '--plan-id' or t.startswith('--plan-id=')) for t in remaining)
        and any(v in remaining for v in _BODY_CONSUMER_VERBS)
    ):
        remaining = [*remaining, '--plan-id', router_plan_id]
    sys.argv = [sys.argv[0], *remaining]
    if project_dir is not None:
        set_default_cwd(project_dir)

    parser = create_workflow_cli(
        description='PR workflow operations',
        epilog="""
Examples:
  github_pr.py fetch-comments --pr 123
  github_pr.py fetch_findings --pr-number 123 --plan-id EXAMPLE-PLAN
  github_pr.py post_responses --pr-number 123 --plan-id EXAMPLE-PLAN
""",
        subcommands=[
            {
                'name': 'fetch-comments',
                'help': 'Fetch PR review comments (raw)',
                'handler': cmd_fetch_comments,
                'args': [
                    {'flags': ['--pr'], 'type': int, 'help': "PR number (default: current branch's PR)"},
                    {'flags': ['--unresolved-only'], 'action': 'store_true', 'help': 'Only return unresolved comments'},
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': False,
                        'default': None,
                        'help': 'Plan identifier (accepted for routing uniformity)',
                    },
                ],
            },
            {
                'name': 'fetch_findings',
                'help': 'FIND: fetch + pre-filter + file one pr-comment finding per surviving comment (body quarantined under raw_input)',
                'handler': cmd_fetch_findings,
                'args': [
                    {'flags': ['--pr-number'], 'dest': 'pr_number', 'type': int, 'required': True, 'help': 'PR number'},
                    {'flags': ['--plan-id'], 'dest': 'plan_id', 'required': True, 'help': 'Plan ID for finding store'},
                    {
                        'flags': ['--required-bots'],
                        'dest': 'required_bots',
                        'nargs': '?',
                        'const': '',
                        'default': '',
                        'help': (
                            'Comma-joined bot_kinds whose participation is REQUIRED (e.g. '
                            '"coderabbit"). A required bot\'s silence is a failure and gates the '
                            'review-completeness quorum. This list classifies, it does NOT admit: a comment '
                            'from a bot outside both lists is still ingested and its bot is reported in '
                            'unclassified_bots. May be supplied bare (no value), which reads as the empty '
                            'list — identical to omitting it.'
                        ),
                    },
                    {
                        'flags': ['--optional-bots'],
                        'dest': 'optional_bots',
                        'nargs': '?',
                        'const': '',
                        'default': '',
                        'help': (
                            'Comma-joined bot_kinds whose participation is OPTIONAL (e.g. "sourcery"). An '
                            "optional bot's silence is not a failure and never gates mark-done. Like "
                            '--required-bots this classifies rather than admits; see '
                            'automatic-review/standards/bot-participation-contract.md. May be supplied bare '
                            '(no value), which reads as the empty list — identical to omitting it.'
                        ),
                    },
                ],
            },
            {
                'name': 'post_responses',
                'help': 'RESPOND: apply triaged dispositions (thread-reply + resolve-thread) back to the PR, keyed by hash_id',
                'handler': cmd_post_responses,
                'args': [
                    {'flags': ['--pr-number'], 'dest': 'pr_number', 'type': int, 'required': True, 'help': 'PR number'},
                    {'flags': ['--plan-id'], 'dest': 'plan_id', 'required': True, 'help': 'Plan ID for finding store'},
                    {
                        'flags': ['--send-unstamped-fixed'],
                        'dest': 'send_unstamped_fixed',
                        'action': 'store_true',
                        'default': False,
                        'help': (
                            'Transmit a fixed finding that carries no stamped fix commit in this pass, with '
                            'its stored reply unchanged, instead of holding it as deferred_until_commit '
                            '(no_fix_commit). Passed by a caller that runs no later respond pass: every '
                            'verification-feedback producer except finalize-feedback, whose held replies '
                            'the phase-6-finalize hook transmits after it stamps the fix commit. A finding '
                            'that does carry a stamp is unaffected: its commit is still checked against '
                            "the pull request head, and its reply still waits for that head's CI to pass."
                        ),
                    },
                ],
            },
            {
                'name': 'pull_request_runs',
                'help': (
                    'READ: report whether any pull_request-event workflow run exists for the PR '
                    '(the PR-wide not_triggered observable)'
                ),
                'handler': cmd_pull_request_runs,
                'args': [
                    {'flags': ['--pr-number'], 'dest': 'pr_number', 'type': int, 'required': True, 'help': 'PR number'},
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': False,
                        'default': None,
                        'help': 'Plan identifier (accepted for routing uniformity)',
                    },
                ],
            },
            {
                'name': 'bot_completion',
                'help': "READ: report a bot's check-run completion state ({status, in_progress, completed}) for the PR HEAD",
                'handler': cmd_bot_completion,
                'args': [
                    {'flags': ['--pr-number'], 'dest': 'pr_number', 'type': int, 'required': True, 'help': 'PR number'},
                    {
                        'flags': ['--bot-kind'],
                        'dest': 'bot_kind',
                        'required': True,
                        'help': (
                            'Reviewer bot_kind (e.g. coderabbit). Its registry completion_check_name is '
                            'resolved internally; a bot with an empty completion_check_name reports status '
                            'no_check_name so the caller falls back to the review_bot_buffer_seconds wait.'
                        ),
                    },
                    {
                        'flags': ['--wait-seconds'],
                        'dest': 'wait_seconds',
                        'type': int,
                        'required': False,
                        'default': None,
                        'help': (
                            'Wait, bounded, until the check-run completes: re-read it until it concludes or '
                            'this many seconds have passed, and add timed_out and waited_seconds to the '
                            f'result. Clamped to the window-derived per-call hold ({_bot_completion_wait_hold()} s '
                            'on the active target, foreground window minus a read and serialisation margin); '
                            're-issue the call for a longer budget. Omit for the single read.'
                        ),
                    },
                    {
                        'flags': ['--interval-seconds'],
                        'dest': 'interval_seconds',
                        'type': int,
                        'required': False,
                        'default': _BOT_COMPLETION_DEFAULT_INTERVAL_SECONDS,
                        'help': (
                            'Seconds between two reads under --wait-seconds '
                            f'(default: {_BOT_COMPLETION_DEFAULT_INTERVAL_SECONDS}). Ignored without it.'
                        ),
                    },
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': False,
                        'default': None,
                        'help': 'Plan identifier (accepted for routing uniformity)',
                    },
                ],
            },
        ],
    )
    args = parser.parse_args()
    from triage_helpers import print_toon as _output_toon

    return _output_toon(args.func(args))


if __name__ == '__main__':
    safe_main(main)()
