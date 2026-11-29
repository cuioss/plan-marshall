#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Step-done PARTICIPATION predicate for the ``plan-marshall:automatic-review`` guard.

Deterministic, no-LLM helper the ``automatic-review`` "Mark Step Complete" guard
consults BEFORE the terminal-clean ``mark-step-done``. It answers one question
against the per-plan ``pr-comment`` findings store: is every REQUIRED review bot
accounted for — meaning each required bot is a PROVEN participant AND has no
unresolved (``pending``) finding left?

**The verdict proves PARTICIPATION only — never review QUALITY.**
``participation_complete: true`` means every required bot was observed
publishing a review artifact against this diff and its findings are triaged. It
does NOT mean the diff was reviewed well, or reviewed meaningfully at all. A bot
can publish a valid participation artifact and still miss every real defect: on
#1027 PR-Agent posted its Guide — valid participation — while reporting "no
major issues" on a diff in which CodeRabbit found two Major defects. **A
satisfied quorum is not a reviewed diff**, and no caller may render it as one.
Every field this module returns is named and documented against that ceiling.

Participation is EVIDENCE-TYPED, not presence-typed. The caller supplies
``participated_bots`` as ``bot_kind:evidence_kind`` pairs produced by
``github_pr fetch_findings``; a bot counts as a proven participant only when its
``evidence_kind`` is one of the publish shapes its registry record declares in
``participation_evidence``. The admissible vocabulary is CLOSED to publish shapes,
and that closure is the structural guard behind the **diff-derived-evidence rule**:
a publish shape is an artifact the bot produced against the diff, whereas a
body-derived signal — anything a reviewer could have produced by reading the PR
description alone, including the Intent section the PR body carries — has no
publish shape and therefore no admissible evidence kind. It can never discharge a
review obligation. A bot declaring no evidence shape resolves FAIL-CLOSED: it can
never be proven a participant.

**The quorum is over ``required_bots`` ONLY.** An optional bot never gates
``participation_complete``: its silence is not a failure, so it can never hold
the step open. Optional bots are still classified and reported for visibility —
the guard shows what the optional reviewers did — but their membership in
``pending_bots`` / ``unproven_bots`` is informational and contributes nothing to
``participation_complete``. See
``automatic-review/standards/bot-participation-contract.md`` for the
required-vs-optional semantics.

Two independent incompleteness classes are surfaced separately so the guard can
name the offending bots:

- ``unproven_bots`` — bots that produced NO ``pr-comment`` finding at all AND
  are not accounted-for as *settled*. A bot whose review is still genuinely
  awaited (nothing posted, review window still open) leaves no finding, so the
  store is silent on it. Only a REQUIRED entry here blocks.
- ``pending_bots`` — bots that DID produce a finding but still carry at least one
  ``resolution == 'pending'`` finding (fetched, not yet triaged). Only a REQUIRED
  entry here blocks, and only once triage has run.

Participation accounting: a bot with ZERO stored findings has NOT necessarily gone
un-heard. A proven participant that filed no actionable finding reviewed the diff
and had nothing to say — ``participated_but_empty``, an accounted-for outcome, not
an incompleteness. This stops the guard manufacturing an infinite loop-back for a
bot whose review landed as pure noise.

Every required bot is classified into exactly one **state**. All but one are the
closed non-participation taxonomy owned by
``standards/bot-participation-contract.md`` (``absent``, ``in_progress``,
``refused_awaitable``, ``refused_hard``, ``refused_unknown``,
``refused_structural``, ``participated_but_empty``, ``participated_stale``,
``declined``, ``not_triggered``, ``unregistered_kind``); the remaining one,
``participated``, is its complement — the bot delivered a usable review — and is not
a non-participation. The taxonomy's SIZE is deliberately not restated in this prose:
the members are enumerated instead, so a reader who wants a total counts the
enumeration and a member added later cannot leave a stale numeral behind it.

The FOUR refusal states are decided from a DEFAULT mapping plus overrides on it, and
no bot-name literal appears here. The default is the refusing bot's registry
three-valued ``rate_limit_class`` (``awaitable_window`` -> ``refused_awaitable``,
``hard_quota`` -> ``refused_hard``, ``unknown`` -> ``refused_unknown``), total over
the declared values so none is collapsed into another. TWO observations displace that
default, both per-refusal facts outranking a per-bot declaration:

- a refusal NO arm of the recognition stack could READ resolves to
  ``refused_unknown``, whatever the bot declares. Nothing about an unparsed notice is
  known, so the declared-ignorance member is the only honest one — deferring to the
  class here would assert a reset window nobody observed.
- a refusal whose observed CAUSE is ``size`` resolves to ``refused_structural``: the
  diff is over a per-PR ceiling, so the same request never succeeds while the diff is
  this size.

Two members are their OWN rather than folded into a neighbour, for the same reason
each time — a fold makes the guard prescribe a remedy that cannot work:

- ``refused_unknown`` is not ``refused_hard``. A declared *we-do-not-know* is not a
  positive *hard quota* finding, and rendering it as one steered an operator toward
  "waiting is futile, force it" for a refusal shape that had simply never been
  observed.
- ``refused_structural`` is not a cause label on a temporal member. The remedy sets
  are DISJOINT: a temporal refusal is answered by waiting or accepting the gap, a
  structural one by splitting the diff, accepting the gap, or disabling the reviewer
  for this PR — and NEVER by waiting. A taxonomy carrying only temporal members
  therefore offers a non-option on the size branch, handing the operator a wait for a
  ceiling that waiting does not move. The cause is consulted BEFORE the class because
  it is observed per refusal while the class is declared per bot, and one bot can
  refuse for both causes at one class.

``participation_complete`` is TRIAGE-STATE AWARE (``triage_ran``):

- ``triage_ran == False`` (the default — the FIND-only automatic-review step,
  BEFORE the dispatcher-owned unified triage runs): a ``pending`` finding is the
  EXPECTED awaiting-triage state and does NOT count as incompleteness, so
  ``participation_complete`` is false when a REQUIRED bot produced NO finding.
  This is what stops the guard manufacturing a loop-back on findings
  that are pending only because triage has not run yet.
- ``triage_ran == True`` (triage has run): a still-``pending`` finding on a
  REQUIRED bot IS a real incompleteness and blocks alongside an unproven
  required bot.

Either mode additionally reports ``foreign_unanswered_findings``: a finding filed
for a pull request this read is not scoped to that holds a decided answer with a
rationale no provider received. That cause is not a bot state, so it gates in BOTH
modes, and a non-empty set makes ``participation_complete`` false however the bot
states resolve — see :func:`_is_unanswered`.

``pending_bots`` and ``unproven_bots`` are emitted for visibility in BOTH modes
and span required ∪ optional; on the BOT axis only the REQUIRED subset contributes
to ``participation_complete``, and only ``pending``'s contribution additionally
depends on ``triage_ran``. The foreign-unanswered axis contributes independently of
both, as stated above. The predicate fails closed over the required set: a
plan with no findings yet reports every required bot as ``absent`` and
``participation_complete: false`` in both modes, so the guard never marks the
step done on an empty store. An EMPTY ``required_bots`` is a valid configured
state — the bot quorum is vacuously satisfied — but the verdict is still
``false`` while ``foreign_unanswered_findings`` is non-empty.

Usage:
    review_completeness.py check --plan-id <id> [--pr-number <n>] [--required-bots [<csv>]] [--optional-bots [<csv>]] [--participated-bots [<csv>]] [--in-progress-bots [<csv>]] [--refused-bots [<csv>]] [--stale-participation-bots [<csv>]] [--declined-bots [<csv>]] [--finished-review-bots [<csv>]] [--unrecognised-refusal-bots [<csv>]] [--not-triggered] [--triage-ran] [--refused-causes [<csv>]] [--refusal-size-caps [<csv>]] [--measured-diff-size [<s>]]
    review_completeness.py deficit --plan-id <id> [--required-bots [<csv>]] [--optional-bots [<csv>]] [--participated-bots [<csv>]] [--in-progress-bots [<csv>]] [--refused-bots [<csv>]] [--stale-participation-bots [<csv>]] [--declined-bots [<csv>]] [--finished-review-bots [<csv>]] [--unrecognised-refusal-bots [<csv>]] [--not-triggered] [--refused-causes [<csv>]] [--refusal-size-caps [<csv>]] [--min-deficit <n>]
    review_completeness.py size-caps
    review_completeness.py roster --plan-id <id>
    review_completeness.py trigger-bot --plan-id <id> [--pr-number <n>] [--required-bots [<csv>]] [--optional-bots [<csv>]] [--stale-participation-bots [<csv>]] [--finished-review-bots [<csv>]] [--reviewed-commit-sha [<sha>]] [--head-sha [<sha>]]
    review_completeness.py --help

Every list flag above takes an OPTIONAL value: it may be supplied bare (the flag
with no value at all), which reads exactly the same as omitting it — the empty
list. A caller that interpolates an empty variable into the command line
therefore produces the empty-list reading rather than an argparse rejection. The
relaxation is a parser-robustness change ONLY: an empty required-bots list is
still the vacuously-satisfied quorum, and no empty list ever launders an
unproven bot into a pass.

``--measured-diff-size`` takes an optional value for the SAME transport reason,
and it is NOT a list flag — it is a single scalar, parsed by nobody and echoed
onto the return. What it shares with the list flags is the caller: both
documented call sites interpolate it unconditionally into one command block, so
an unmeasured diff reaches this parser in one of two forms. A quoted empty
placeholder arrives as an empty VALUE — the executor keeps an empty string that
is the value of the option before it. An unquoted empty placeholder is removed
by the shell and arrives as a BARE flag. Both read as ``''``, exactly as omitting
the flag does, so the value contract is unchanged — an unmeasured size is
reported as unknown and never as ``0``, which would read as an empty diff refused
for being too big.

**THE PAIR-FORM SET IS DECLARED HERE, ONCE.** This module's ``_parse_bot_observations``
is the single source of the form partition; every other site cross-references this
paragraph rather than keeping its own copy, and the sites that do carry a copy are
covered by a parity assertion rather than hand-maintained.

The list flags split into two FORMS, and a token forwarded to the wrong form is a
loud caller error rather than a silent misparse. FOUR flags are pair-form, taking
``bot_kind:value`` tokens:

- ``--participated-bots`` and ``--stale-participation-bots`` — EVIDENCE-TYPED, so
  their value is an ``evidence_kind``. These are the exact shapes
  ``github_pr fetch_findings`` emits in ``participated_bots[]`` and
  ``stale_participation_bots[]``, forwarded verbatim.
- ``--refused-causes`` and ``--refusal-size-caps`` — their value is a plain
  ``value`` (a cause, a stated cap) rather than an evidence kind, from
  ``refused_causes[]`` and ``refused_size_caps[]``.

Every REMAINING list flag is bare-form (``bot_kind`` tokens only). The partition is
not a remembered list: it is exactly the routing in ``_parse_bot_observations`` —
pair-form is what routes through ``parse_participation`` /
``parse_stale_participation`` / ``parse_causes``, bare-form is what routes through
``_split_bots`` — and a test derives both sets from that routing so this paragraph
cannot drift from the parser.

A bare kind on a pair-form flag, or a pair on a
bare-form flag, is REJECTED as a malformed caller error (``status: error``,
non-zero exit, no ``participation_complete`` field — read as an UNKNOWN verdict):
a dropped bare kind would resolve to ``absent`` (a blocking member) and a misread
pair would match no configured bot, both manufacturing a confident verdict over a
misparsed population. An empty value is the empty list, never a malformed token.

The two pair-form parses differ in ONE respect, and it is deliberate:
``parse_participation`` applies the participation admissibility filter,
``parse_stale_participation`` does not. See that function for why re-applying it
downgraded ``participated_stale`` to ``absent``.

Subcommands:
    check      Report whether every REQUIRED bot's PARTICIPATION is proven and triaged.
    deficit    Report whether a REQUIRED reviewer under-produced against a real
               baseline — a REVIEWER-QUALITY signal, never a merge verdict.
    size-caps  Report which registered reviewers declare a diff-SIZE ceiling — the
               ADVANCE-disclosure surface. It reads the registry, not a PR, so it is
               answerable BEFORE any review is requested: a structural ceiling is a
               property of the reviewer, so a plan whose footprint will exceed one can
               learn at outline time that the reviewer will not review it, instead of
               discovering it as an unexplained non-participation at the merge gate.
    roster     Read the configured review-bot roster, distinguishing an UNREADABLE
               roster from a readable EMPTY one. A failed step-params read returns
               ``status: error`` / ``error: roster_unreadable`` / ``roster_read: false``
               and carries NO bot list; a readable roster returns ``roster_read: true``
               with both lists, empty when nobody is configured. The caller stops on
               the error — an unreadable roster is never forwarded as an empty one.
    trigger-bot
               List every bot a re-review must be requested from after a fix commit,
               required bots first: the bots whose participation is stale at the
               current HEAD, joined with the bots that have stored findings. A bot
               declaring ``review_complete_after_handling`` is withheld from both
               lists and reported in ``review_complete_bots`` instead, because its
               stale participation is a qualifying review on record. Its
               ``--required-bots`` / ``--optional-bots`` are bare-form and its
               ``--stale-participation-bots`` is pair-form, exactly as on ``check``.

Return TOON shape (trigger-bot):
    status: success
    trigger_bots[N]:                     # every bot to trigger, required bots first
      - bot
    required_stale_bots[N]:              # the required bots whose participation is stale
      - bot
    stored_finding_bots[N]:              # the bots with a stored finding, joined or not
      - bot
    stored_findings_stale: true|false    # whether the stored-finding bots were joined
    review_complete_bots[N]:             # flagged bots whose handled review completes them
      - bot
    unclassified_bots[N]:                # candidates in neither list — not triggered
      - bot
    store_scope: pr|unscoped              # whether the stored-finding join was PR-scoped
    unscoped_stored_findings: <n>         # emitted only when non-empty — PENDING stored
    unscoped_stored_finding_ids[N]:       # rows whose PR could not be placed (legacy rows
      - hash_id                           # on a plan that spans more than one PR)

Return TOON shape (check):
    status: success
    participation_complete: true|false
    proves: participation_only
    review_state_summary: <compact reviewer-state distribution>   # emitted only when non-empty
    pending_bots[N]:                     # emitted only when non-empty
      - bot
    unproven_bots[N]:                    # emitted only when non-empty
      - bot
    bot_states[N]{bot_kind,state}: ...   # one row per required ∪ optional bot
    known_bot_kinds[N]:                  # the live registry kind set every configured
      - kind                             # token was checked against (ADR-019 coverage
                                         # discriminator). Emitted ONLY when at least
                                         # one token resolved unregistered_kind — it is
                                         # the remedy for that verdict, and noise
                                         # without it. Always present in the payload.
    measured_diff_size: <how big the refused diff was>   # emitted only alongside a non-empty refusal_causes
    refusal_causes[N]{bot_kind,cause,cap}: ...  # emitted only when non-empty — the size/quota CAUSE axis per refusing bot, with the ceiling its notice stated (``unknown`` when it stated none)
    guard_action: loop_back|escalate_ask    # what the guard DOES with the BOT states it
                                         # classified. ``loop_back`` needs no further
                                         # field; the escalation names the fields below.
                                         # It never covers the foreign-unanswered cause,
                                         # which is not a bot state: that verdict carries
                                         # its own fields, and a consumer acts on them.
    guard_reason: refused_structural     # escalation only — the member that selected it
    guard_bot_kind: bot                  # escalation only — the REQUIRED bot that refused
    guard_refusal_cause: size            # escalation only
    guard_refusal_class: <bot's rate_limit_class>  # escalation only — the declared class,
                                         # reported because the refusal_structural envelope
                                         # carries refusal_class; never consulted for routing
    guard_cap: <ceiling its notice stated|unknown>       # escalation only
    guard_refused_diff_size: <measured diff|unknown>     # escalation only — the size
                                         # of the refused diff (a DIFFERENT field from
                                         # measured_diff_size, which the refusal_causes
                                         # overlay prints)
    guard_unproven_bots[N]:              # escalation only — EVERY unproven REQUIRED bot,
      - bot                              # not only the one that refused: accepting the
                                         # gap authorizes past all of them
    guard_prompt_options[N]:             # escalation only — never contains a wait
      - <operator option>
    store_scope: pr|unscoped             # whether the findings read was PR-scoped
    unscoped_stored_findings: <n>        # emitted only when non-empty — PENDING stored
    unscoped_stored_finding_ids[N]:      # rows whose PR could not be placed (legacy rows
      - hash_id                          # on a plan that spans more than one PR)
    foreign_stored_findings: <n>         # emitted only when non-zero — rows filed for
                                         # OTHER pull requests
    foreign_stored_finding_ids[N]:       # emitted only when non-empty — every such row's
      - hash_id                          # hash id, so the set is named and not only counted
    foreign_unanswered_findings: <n>     # emitted only when non-zero — the subset of those
                                         # rows carrying a rationale that never reached a
                                         # provider (a close-and-reopen leaves them behind)
    foreign_unanswered_finding_ids[N]:   # emitted only when non-empty — the ids of that subset
      - hash_id                          # a non-empty set holds `participation_complete: false`
    foreign_unanswered_finding_rows[N]{hash_id,pr_number}: ...  # emitted only when non-empty —
                                         # each unanswered row with the PR it must be answered on

Return TOON shape (size-caps):
    status: success
    size_capped_reviewers[N]{bot_kind,structural_cap,cap_extractable}: ...  # one row per REGISTERED bot

Return TOON shape (deficit):
    status: success
    verdict: deficit|clean|unassessable
    proves: reviewer_quality_only
    gates_merge: false
    baseline_max: <int>
    baseline_reviewers[N]: ...           # emitted only when non-empty
    required_reviewed[N]: ...            # emitted only when non-empty
    deficit_reviewers[N]{bot_kind,findings,deficit}: ...   # emitted only when non-empty
    reviewers[N]{bot_kind,reviewed,finding_count,state}: ...  # the published population
"""

from __future__ import annotations

import argparse
import re
import sys

import bot_registry
from _findings_core import query_findings
from _findings_store_state import as_unresolved_store_error
from review_gate_delta import should_await_refusal
from toon_parser import serialize_toon

# The state every classified bot resolves to. Every member below except
# ``participated`` is part of the closed NON-participation taxonomy owned by
# ``standards/bot-participation-contract.md``; ``participated`` is its complement
# (the bot delivered a usable review) and is deliberately NOT a member of that
# taxonomy — it is the success case the taxonomy exists to distinguish from. The
# member COUNT is not stated here on purpose: these declarations are the source a
# count would be derived from, so restating one beside them only creates something
# that can go stale.
STATE_ABSENT = 'absent'
STATE_IN_PROGRESS = 'in_progress'
STATE_REFUSED_AWAITABLE = 'refused_awaitable'
STATE_REFUSED_HARD = 'refused_hard'
# Declared ignorance about whether waiting helps. Reached two ways, and the second is
# an OVERRIDE of the class mapping rather than a value of it:
#
#  1. the refusing bot's registry ``rate_limit_class`` declared ``unknown`` (or a value
#     that is neither ``awaitable_window`` nor ``hard_quota``): the bot published a
#     refusal, but its refusal shape has never been observed, so whether the window
#     reopens is genuinely not known.
#  2. the refusal was one NO arm of the recognition stack could READ. Here the bot's
#     declared class is DISPLACED: an unparsed notice supports no claim about its own
#     awaitability, so a bot declaring ``awaitable_window`` still lands here rather
#     than being offered a wait on a window nobody observed.
#
# Its OWN member rather than a fold into ``refused_hard`` — a binary
# ``== 'awaitable_window'`` test over the three-valued field rendered this declared
# ignorance as a positive hard-quota finding.
STATE_REFUSED_UNKNOWN = 'refused_unknown'
# The bot published a refusal whose CAUSE is a ceiling on the DIFF ITSELF — it is over
# a per-PR size budget. Structural rather than temporal: the other three refusal members
# all say *not now*, and the same request succeeds once the limit moves; this one says
# *not this diff*, and the same request never succeeds while the diff is this size.
#
# It is its OWN member rather than a cause label on top of one of them because the
# REMEDY SETS ARE DISJOINT. A temporal refusal is answered by waiting or by accepting
# the gap; a structural one is answered by splitting the diff, accepting the gap, or
# disabling the reviewer for this PR — and never by waiting. A taxonomy that carries
# only temporal members therefore offers a NON-OPTION on the size branch: it hands the
# operator "wait" for a limit that the registry itself documents as unaffected by
# waiting. Modelling the cause as advisory metadata alongside a temporal member does not
# close that, because every consumer routes on the member.
#
# The cause axis DOMINATES the awaitability axis for this member, deliberately.
# ``rate_limit_class`` is declared per BOT while a cause is observed per REFUSAL, and a
# bot can refuse for both causes at one class (Sourcery's per-PR size ceiling and its
# weekly quota are both ``hard_quota``), so the per-refusal observation is the more
# specific evidence and wins — the same evidence-strength ordering ``classify_bot``
# already applies elsewhere.
STATE_REFUSED_STRUCTURAL = 'refused_structural'
STATE_PARTICIPATED_BUT_EMPTY = 'participated_but_empty'
# Never the bare ``stale``: the state is a PARTICIPATION that went stale, and the
# short name loses the distinction from a bot that never published at all.
STATE_PARTICIPATED_STALE = 'participated_stale'
# The bot was asked to review the merge candidate (a re-review was triggered) and
# answered WITHOUT producing a review of it — an incremental-review DECLINE
# (``head_sha_verified: false``). What that verdict rests on is stated once, in
# ``bot-participation-contract.md`` § "Detecting a decline"; it is deliberately not
# restated here. Distinct from ``participated_stale`` (a review that exists
# but predates the merge candidate) and from the refusal members (an explicit
# rate-limit / quota / size notice): the bot engaged but declined this commit, so
# re-triggering it produces another decline rather than a review.
STATE_DECLINED = 'declined'
# A REFINEMENT of ``absent``, not a sibling of it: the bot published nothing AND
# nothing could have been published, because no pull_request-event run exists for
# the PR at all. It is PR-wide rather than per-bot — the same condition holds for
# every bot on the PR — which is why its input is a single bool rather than an
# observation set keyed by bot.
STATE_NOT_TRIGGERED = 'not_triggered'
# A REFINEMENT of ``absent``, and the only member keyed to the CONFIGURATION rather
# than to an observation: the configured token matches no member of the live registry
# kind set, so there is no reviewer by that name for an observation to be about.
# Nothing could ever have been observed under it, either — participation is keyed by a
# ``bot_kind`` DERIVED from the author login, and a token outside that codomain can
# never enter ``participated_bots``.
#
# Its OWN member rather than a fold into ``absent``, for the reason every refinement
# here exists: the REMEDIES ARE DISJOINT. ``absent`` says a reviewer we know was asked
# and did not answer, so its remedy is to chase the reviewer. This member says the NAME
# matches no reviewer we know, so its remedy is to FIX THE NAME. Rendering it as
# ``absent`` is precisely what sends an operator to chase a review that already
# existed, which is a diagnosis cost, not a detection one.
#
# Blocking exactly as ``absent`` is — it is a member of :data:`_UNPROVEN_STATES` — so
# the barrier still fails closed. Dropping an unknown token instead would replace a
# confusing block with a SILENT PASS, which is strictly worse: the quorum would then
# be satisfied by a reviewer nobody ever configured.
STATE_UNREGISTERED_KIND = 'unregistered_kind'
STATE_PARTICIPATED = 'participated'

# The states that leave a REQUIRED bot's participation unproven. A required bot in
# any of these holds the step open; ``participated_but_empty`` and ``participated``
# are both accounted-for outcomes and never block. ``participated_stale`` DOES
# block — the bot published against an earlier HEAD, so nothing has reviewed the
# current diff — but its remedy is a re-review trigger, not the non-participation
# escalation ``absent`` calls for.
_UNPROVEN_STATES = frozenset(
    {
        STATE_ABSENT,
        STATE_IN_PROGRESS,
        STATE_REFUSED_AWAITABLE,
        STATE_REFUSED_HARD,
        STATE_REFUSED_UNKNOWN,
        STATE_REFUSED_STRUCTURAL,
        STATE_PARTICIPATED_STALE,
        STATE_DECLINED,
        STATE_NOT_TRIGGERED,
        STATE_UNREGISTERED_KIND,
    }
)

# The refusal CAUSE that resolves to the STRUCTURAL member. The vocabulary is the
# producer's (``_github_pr.REFUSAL_CAUSE_SIZE``); this is the one value that is
# state-determining rather than advisory, because it is the one whose remedy set is
# disjoint from every temporal member's. Any other cause the producer emits stays
# advisory and leaves the awaitability split untouched.
CAUSE_SIZE = 'size'

# The states that mean a reviewer REVIEWED THE DIFF AT ALL — the reviewed-at-all
# predicate the counting rule and the deficit signal (below) both read. Both are a
# proven publish shape against the merge candidate: ``participated`` filed at least
# one finding, ``participated_but_empty`` reviewed and found nothing. Every other
# state is a non-review (a refusal, an absence, a stale or in-flight publish), so it
# can be neither a deficit baseline nor a meaningful finding count. A bot declaring
# ``review_complete_after_handling`` reaches both states on a review of an EARLIER
# head too, because that review completes it — so for such a bot the pair means
# "reviewed", not necessarily "reviewed this head".
_REVIEWED_STATES = frozenset({STATE_PARTICIPATED, STATE_PARTICIPATED_BUT_EMPTY})

# The two actions the participation guard can take on a ``participation_complete:
# false`` verdict. ``LOOP_BACK`` is the ordinary default: treat the unproven
# participation as an un-surfaced review and re-enter FIND. ``ESCALATE_ASK`` is the
# STRUCTURAL exception — a required bot whose refusal is a ceiling on the DIFF gets
# asked about, because no loop-back can change its answer.
GUARD_ACTION_LOOP_BACK = 'loop_back'
GUARD_ACTION_ESCALATE_ASK = 'escalate_ask'

# The STRUCTURAL escalation's operator options — the dispatcher's own labels, verbatim
# from the branch table that routes the operator's selection
# (``phase-6-finalize/SKILL.md`` § item 7a, ``branch-cleanup.md`` § "Structural refusal").
# ⛔ They are NOT free prose: the dispatcher branches on these exact strings, so a leaf
# returning a differently-worded pair would render options that match no documented
# branch and hand the operator a selection nothing acts on. A wait option here would
# also be the non-option ``refused_structural`` exists to remove — the ceiling is a
# property of the diff, so waiting is guaranteed to fail.
GUARD_STRUCTURAL_OPTIONS = (
    'Split the PR into diffs under the cap',
    'Accept the coverage gap (record reason)',
)


def list_bots_for_trigger(
    stale_participation_bots: list[str],
    stored_finding_bots: list[str],
    required_bots: list[str],
    optional_bots: list[str] | None = None,
    stored_findings_stale: bool = False,
    finished_review_bots: list[str] | None = None,
) -> dict:
    """Return every bot a re-review trigger should address, required bots first.

    Trigger B re-requests a review after a fix commit moved HEAD. Two sources say
    a bot's review is out of date, and the list is their union:

    - ``stale_participation_bots`` — the bots the producer reports in
      ``stale_participation_bots[]`` at the current HEAD: each published a review
      that predates the merge candidate. This source does not depend on a stored
      finding, which is the point of it. A bot whose only comment was filtered as
      noise files no finding, so a list built from stored findings alone never
      names it and its stale review is never refreshed.
    - ``stored_finding_bots`` — the bots with a filed ``pr-comment`` finding.
      They are joined only when ``stored_findings_stale`` is true, i.e. when the
      commit those findings were filed against is not the current HEAD.

    A flagged bot's stale participation is a QUALIFYING REVIEW ON RECORD, not an
    out-of-date obligation. For a bot declaring ``review_complete_after_handling``
    the handled review completes it, so it is removed from the whole candidate
    population — the stale source AND the stored-finding join — and never reaches a
    trigger list. It is reported in ``review_complete_bots`` so a caller can tell
    "done, no trigger owed" from "silent, trigger owed". A flagged bot with no
    admitted review keeps its place, so a pull request with no qualifying review
    still triggers the bot.

    Only a bot the configuration classifies is triggered: a candidate in neither
    ``required_bots`` nor ``optional_bots`` is reported in ``unclassified_bots``
    and left out of the list.

    Returns a dict with:

    - ``trigger_bots`` — every classified candidate, required bots first in the
      caller's ``required_bots`` order, then the optional ones sorted by name.
    - ``required_stale_bots`` — the required bots named by the participation
      source. A required bot whose review is stale holds the step open and no
      wait refreshes it, so these are triggered even when the operator has not
      opted in to re-review after a fix commit.
    - ``stored_finding_bots`` — the stored-finding population that was read,
      whether or not it was joined, sorted by name.
    - ``stored_findings_stale`` — whether that population was joined.
    - ``review_complete_bots`` — the flagged bots removed from the stale set
      because a qualifying handled review already completes them.
    - ``unclassified_bots`` — candidates left out because no list names them.
    """
    required = list(required_bots)
    required_set = set(required)
    optional_set = set(optional_bots or [])
    stale_all = set(stale_participation_bots)
    stored_set = set(stored_finding_bots)
    candidates = set(stale_all)
    if stored_findings_stale:
        candidates |= stored_set
    # Applied to the WHOLE candidate population, and keyed on the producer's
    # finished-review report — never on the flag alone. A stored finding or a stale
    # report proves the bot PUBLISHED something; only ``finished_review_bots`` proves
    # a review actually finished, and a marker-bearing comment that is not a finished
    # review must keep its trigger.
    done_set = {
        bot
        for bot in candidates
        if bot_registry.review_complete_after_handling(bot) and bot in set(finished_review_bots or [])
    }
    stale_set = stale_all - done_set
    candidates -= done_set

    trigger_bots = [bot for bot in required if bot in candidates]
    trigger_bots += sorted(bot for bot in candidates if bot in optional_set and bot not in required_set)
    return {
        'status': 'success',
        'trigger_bots': trigger_bots,
        'required_stale_bots': [bot for bot in required if bot in stale_set],
        'stored_finding_bots': sorted(stored_set),
        'stored_findings_stale': stored_findings_stale,
        'review_complete_bots': sorted(done_set),
        # Read from the UNFILTERED population: a flagged bot configured in neither
        # roster list is a misconfiguration warning, and the done filter must not
        # swallow it.
        'unclassified_bots': sorted(
            (stale_all | (stored_set if stored_findings_stale else set())) - required_set - optional_set
        ),
    }


# Deficit-signal verdicts (D2). A REVIEWER-QUALITY observation about a required
# reviewer's YIELD, never a merge verdict and never a participation verdict.
DEFICIT_DEFICIT = 'deficit'  # a required reviewer under-produced vs a baseline
DEFICIT_CLEAN = 'clean'  # a baseline exists and no required reviewer under-produced
DEFICIT_UNASSESSABLE = 'unassessable'  # no baseline reviewer reviewed the diff — evidence neither way

# The compact display buckets for the reviewer-state distribution, in canonical
# render order. Each maps one-or-more taxonomy states to a short human label, so a
# reader of ``display_detail`` can tell *reviewed-and-clean* from *nobody-reviewed*
# at a glance — the distinction a bare comment count collapses. Grouped so the label
# answers the reader's question ("did anyone review?") rather than exposing every
# internal state name; the three TEMPORAL refusal members share one ``refused`` bucket,
# while the structural one takes its own (see below).
_STATE_SUMMARY_BUCKETS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ('reviewed', (STATE_PARTICIPATED,)),
    ('empty', (STATE_PARTICIPATED_BUT_EMPTY,)),
    ('refused', (STATE_REFUSED_AWAITABLE, STATE_REFUSED_HARD, STATE_REFUSED_UNKNOWN)),
    # Its OWN bucket rather than a fourth member of ``refused`` above: the three
    # temporal members share a remedy set, so collapsing them costs the reader nothing,
    # whereas folding the structural member in would render "1 refused" for a diff that
    # is simply too big — the same collapse this summary exists to undo for
    # reviewed-vs-nobody-reviewed. A reader who sees ``refused-structural`` knows the
    # remedy without opening ``bot_states``.
    ('refused-structural', (STATE_REFUSED_STRUCTURAL,)),
    ('stale', (STATE_PARTICIPATED_STALE,)),
    ('declined', (STATE_DECLINED,)),
    ('in-progress', (STATE_IN_PROGRESS,)),
    ('not-triggered', (STATE_NOT_TRIGGERED,)),
    # Its OWN bucket rather than a fold into ``absent`` below, on the same reasoning
    # that separates ``not-triggered`` from it: a reader scanning ``display_detail``
    # must be able to tell "a reviewer we know stayed silent" from "this name matches
    # no reviewer we know", because only the second is fixed by editing the config.
    # Collapsing it into ``absent`` here would undo, at the summary line, exactly the
    # distinction the member was added to carry.
    ('unregistered', (STATE_UNREGISTERED_KIND,)),
    ('absent', (STATE_ABSENT,)),
)


class MalformedBotFlag(ValueError):
    """A bot-list flag received a token whose SHAPE does not match the flag's form.

    The flag set is split by form, and BOTH sides of that split are defined by the
    routing in :func:`_parse_bot_observations` — which is where the form partition
    actually lives — rather than by any list written down here or elsewhere.

    Pair-form is every flag that routes through :func:`parse_participation`,
    :func:`parse_stale_participation`, or :func:`parse_causes`; each requires every
    token to be a ``bot_kind:value`` pair, and a bare ``bot_kind`` is malformed.
    Bare-form is every flag that routes through :func:`_split_bots`; each requires a
    bare ``bot_kind``, and a pair is malformed.

    The membership is deliberately NOT enumerated here. A copy goes stale the moment
    a flag is added — which is exactly how ``--unrecognised-refusal-bots`` came to be
    missing from an earlier copy, and how the pair-form side came to name two flags
    after it had grown to four. The module docstring states the partition once, for
    readers; a test derives both sets from the routing so neither statement can drift
    from the parser.

    A malformed token is REJECTED loudly rather than silently reinterpreted. Both
    misparses are polarity-selecting: a bare kind dropped from the pair-form parse
    resolves to ``absent`` (a blocking member), manufacturing a confident false merge
    block against a bot the caller believed participated; a pair fed to a bare-form
    flag becomes a one-off "bot" named ``bot_kind:evidence_kind`` that matches no
    configured bot and vanishes, while the real bot still resolves to ``absent``.
    Raising instead makes the form mismatch a visible caller error the CLI renders as
    ``status: error`` with a non-zero exit and no ``participation_complete`` field.
    """


def parse_participation(raw: str | None, flag: str = '--participated-bots') -> dict[str, str]:
    """Parse a ``bot_kind:evidence_kind`` CSV into a bot -> evidence-kind map.

    Only pairs whose ``evidence_kind`` is one of the publish shapes the bot's
    registry record declares in ``participation_evidence`` are admitted; a
    well-formed pair whose evidence kind is NOT a declared publish shape is dropped.
    This is where the diff-derived-evidence rule is ENFORCED rather than merely
    asserted: the admissible vocabulary is closed to publish shapes, so a
    body-derived signal — anything a reviewer could have produced by reading the PR
    description alone — carries no admissible evidence kind and cannot be laundered
    in as participation.

    A token that is NOT a ``bot_kind:evidence_kind`` pair — a bare ``bot_kind`` with
    no colon, or a pair with an empty side — is a SHAPE violation and is REJECTED
    with :class:`MalformedBotFlag`, never silently dropped. That silent drop is
    precisely the polarity-selecting misparse this rejection closes: the bot would
    fall through to ``absent`` (a blocking member) and manufacture a confident false
    merge block against a bot the caller meant to record as a participant. The
    rejection is the SHAPE check ONLY — a well-formed pair whose evidence kind is
    inadmissible is a semantic non-match, not a caller error, and stays a silent drop
    (the diff-derived-evidence rule above). An empty token (the bare-flag /
    trailing-comma empty-list form) is skipped, not rejected.

    A bot whose registry record declares no evidence shape can never match any
    admissible pair, which is the fail-closed default.
    """
    proven: dict[str, str] = {}
    for entry in (raw or '').split(','):
        entry = entry.strip()
        if not entry:
            continue
        bot_kind, sep, evidence_kind = entry.partition(':')
        bot_kind = bot_kind.strip()
        evidence_kind = evidence_kind.strip()
        if not sep or not bot_kind or not evidence_kind:
            raise MalformedBotFlag(
                f'{flag} expects bot_kind:evidence_kind pairs but received the token '
                f'{entry!r}, which is not a pair. A bare bot_kind neither proves '
                f'participation nor is a valid absence: silently dropping it would '
                f'resolve the bot to absent (a blocking state) and manufacture a false '
                f'merge block, so it is rejected as a caller error.'
            )
        if evidence_kind in bot_registry.participation_evidence(bot_kind):
            proven[bot_kind] = evidence_kind
    return proven


def parse_stale_participation(raw: str | None, flag: str = '--stale-participation-bots') -> dict[str, str]:
    """Parse the STALE-participation pairs: same shape as participation, no filter.

    Pair-form like :func:`parse_participation`, and it enforces the pair SHAPE the
    same way — a bare ``bot_kind`` is still a loud :class:`MalformedBotFlag`. What
    it deliberately does NOT do is re-apply the participation ADMISSIBILITY filter.

    **Why the filter must not run twice.** Admissibility answers *"is this evidence
    that the bot reviewed?"*, and the producer already answered it: a pair only
    reaches ``stale_participation_bots[]`` because the producer admitted it — its
    ``evidence_kind`` matched a declared publish shape AND carried that shape's
    declared content marker where one is declared — and it then FAILED the
    currency test. Re-testing
    admissibility here asks a question that was already settled and can only
    subtract — and when it does subtract, the observation vanishes and the bot
    falls through to ``absent``. That is the exact inversion this parse exists to
    stop: ``absent`` says *nothing was published and the remedy is escalation*,
    while ``participated_stale`` says *a review exists but predates the merge
    candidate, and the remedy is a re-review trigger*. Silently converting the
    second into the first prescribes the wrong remedy with full confidence.

    The skew that makes this reachable is real rather than hypothetical: producer
    and consumer read the registry at different moments, so a publish shape removed
    from a bot's ``participation_evidence`` between the two makes every pair the
    producer emitted inadmissible here.

    **Rejected alternative — raise :class:`MalformedBotFlag` on an inadmissible
    evidence kind.** It would surface the skew loudly instead of dropping it, which
    is the right instinct for a SHAPE error. But this is not a shape error and not a
    caller error: the caller forwarded the producer's own output verbatim. Raising
    turns a producer/consumer registry skew into a HARD STOP at the merge gate —
    the point in the lifecycle where the operator has the least room to manoeuvre,
    and where the honest verdict (``participated_stale``, re-trigger the review) was
    available all along. Admitting the pair keeps the gate answerable and leaves the
    skew to be fixed where it belongs, in the registry.

    Returns the ``bot_kind -> evidence_kind`` map. Callers currently read only the
    keys; the evidence kind is carried so a consumer can report WHICH shape went
    stale without re-parsing.
    """
    stale: dict[str, str] = {}
    for entry in (raw or '').split(','):
        entry = entry.strip()
        if not entry:
            continue
        bot_kind, sep, evidence_kind = entry.partition(':')
        bot_kind = bot_kind.strip()
        evidence_kind = evidence_kind.strip()
        if not sep or not bot_kind or not evidence_kind:
            raise MalformedBotFlag(
                f'{flag} expects bot_kind:evidence_kind pairs but received the token '
                f'{entry!r}, which is not a pair. A bare bot_kind carries no evidence '
                f'kind: silently dropping it would resolve the bot to absent (a '
                f'blocking state prescribing escalation) instead of participated_stale '
                f'(whose remedy is a re-review trigger), so it is rejected as a caller '
                f'error.'
            )
        # NO admissibility filter here — see the docstring. Every well-formed pair
        # is admitted, so a registry skew can never downgrade stale to absent.
        stale[bot_kind] = evidence_kind
    return stale


def parse_causes(raw: str | None, flag: str = '--refused-causes') -> dict[str, str]:
    """Parse a ``bot_kind:{value}`` CSV into a bot -> value map.

    The shared reader for the two per-refusal overlays the producer emits, both
    forwarded verbatim as ``bot_kind:{value}`` tokens:

    - ``--refused-causes`` (from ``refused_causes[]``) — the refusal's CAUSE axis
      (``size`` / ``quota``). A ``size`` cause is STATE-DETERMINING: it resolves the bot
      to ``refused_structural`` whatever its ``rate_limit_class`` declares, because that
      per-bot field cannot separate two causes one bot refuses under. Every other cause
      stays advisory and leaves the awaitability split untouched.
    - ``--refusal-size-caps`` (from ``refused_size_caps[]``) — the diff-size ceiling the
      bot's own notice stated, reported alongside the cause so a recorded gap is
      auditable against the real diff size.

    A token that is not a ``bot_kind:{value}`` pair — a bare ``bot_kind`` with no colon,
    or a pair with an empty side — is a SHAPE violation and is REJECTED with
    :class:`MalformedBotFlag`, the same loud-caller-error discipline the other pair-form
    flags use. Only the FIRST colon splits, so a value containing one survives intact.
    The VALUE is not validated against a closed set here: the vocabulary is the
    producer's, so a value this flag does not recognise is carried through rather than
    dropped. An empty token (the bare-flag / trailing-comma form) is skipped.
    """
    causes: dict[str, str] = {}
    for entry in (raw or '').split(','):
        entry = entry.strip()
        if not entry:
            continue
        bot_kind, sep, cause = entry.partition(':')
        bot_kind = bot_kind.strip()
        cause = cause.strip()
        if not sep or not bot_kind or not cause:
            raise MalformedBotFlag(
                f'{flag} expects bot_kind:value pairs but received the token {entry!r}, '
                f'which is not a pair. A bare bot_kind carries no value; silently dropping '
                f'it would lose the remedy signal the overlay exists to carry — and for a '
                f'size cause it would also lose the state, silently re-classifying a '
                f'structural refusal as a temporal one. It is rejected as a caller error.'
            )
        causes[bot_kind] = cause
    return causes


def _refusal_state(rate_limit_class: str, cause: str | None = None, unrecognised: bool = False) -> str:
    """Map a refusal's observed ``cause`` and the bot's ``rate_limit_class`` to its STATE.

    The bot's declared ``rate_limit_class`` is the DEFAULT mapping, and TWO overrides
    displace it. Both are per-refusal observations outranking a per-bot declaration,
    and they are consulted before the class:

    - ``cause == 'size'`` -> ``refused_structural``, whatever the class says. The diff
      is over a per-PR ceiling, so the same request never succeeds while the diff is
      this size and no temporal member describes it.
    - ``unrecognised`` -> ``refused_unknown``, whatever the class says. No arm of the
      recognition stack could READ this notice, so nothing about it is known — least
      of all whether its window reopens. Deferring to the declared class here is the
      failure this override exists to prevent: a CodeRabbit unrecognised refusal would
      render ``refused_awaitable``, asserting a reset window nobody observed and
      steering the operator to wait on a notice no layer could even parse. The
      declared-ignorance member is the only honest one.
    - otherwise the awaitability split, routed through the production await
      policy (``review_gate_delta.should_await_refusal``) rather than a direct
      class comparison, so the flag owns the await decision in one place:
      awaitable-and-awaited -> ``refused_awaitable`` (the window reopens on its own),
      ``hard_quota`` -> ``refused_hard`` (a budget that does not usefully reopen),
      ``unknown`` / anything else (including awaitable-but-not-awaited) ->
      ``refused_unknown`` (the registry declares ignorance, so whether waiting
      helps is genuinely not known).

    **The two overrides CAN both hold, and the order is what decides that case.** They
    would be contradictory only if they described the SAME refusal — a ``size`` cause is
    read from a notice's own text, which is what ``unrecognised`` denies. But both
    parameters are per-BOT aggregates over a bot's refusals, not per-refusal readings:
    the producer emits one ``unrecognised_refusal[]`` record per COMMENT, and the caller
    passes ``bot in unrecognised_refusal``. A bot that published two refusals — one whose
    text an arm read as a size ceiling, one no arm could read — therefore satisfies both,
    from two different notices, with neither observation wrong.

    ``cause == 'size'`` is consulted FIRST because it is the only one of the two that
    rests on something positively READ. ``unrecognised`` reports an absence — that some
    OTHER notice could not be parsed — and an absence must not erase a ceiling the run
    actually extracted. Taking ``unrecognised`` first would discard that figure and hand
    the operator a wait-or-escalate decision derived from the weaker observation, while
    the real remedy (split the PR under the stated cap) was already in hand.

    The ordering is safe in the awaitability direction, which is what makes it the
    conservative choice rather than merely the more informative one: both members it can
    produce here — ``refused_structural`` and ``refused_unknown`` — are non-awaitable, so
    neither order can ever offer a wait on a bot carrying an unreadable notice. The
    orders differ only in whether the operator is told WHY, and the size cause is the one
    that says.

    **Why the cause outranks the class.** ``rate_limit_class`` is declared once per
    BOT, while a cause is observed per REFUSAL, and one bot can refuse for both causes
    at a single class — Sourcery's per-PR size ceiling and its weekly quota are both
    ``hard_quota``. The per-bot field therefore cannot separate them even in principle,
    and the more specific observation is the one that must win. This is the same
    evidence-strength ordering :func:`classify_bot` applies across its own branches.

    Reading the class first instead would keep the structural case invisible in exactly
    the case that matters most: a bot declaring ``awaitable_window`` that refuses on
    size would resolve ``refused_awaitable``, whose whole meaning is *worth awaiting* —
    handing the caller an await for a limit that no amount of waiting moves.

    ``unknown`` still resolves to its own member, never to ``refused_hard``. A binary
    ``== 'awaitable_window'`` test over the three-valued field mapped everything that
    was not awaitable — ``hard_quota`` and ``unknown`` alike — into ``refused_hard``,
    rendering a declared *we-do-not-know* as a positive *hard quota* finding. Any
    value that is neither of the first two, INCLUDING a malformed or absent one,
    resolves fail-closed to ``refused_unknown`` rather than being asserted as a hard
    quota the registry never declared.
    """
    if cause == CAUSE_SIZE:
        return STATE_REFUSED_STRUCTURAL
    if unrecognised:
        return STATE_REFUSED_UNKNOWN
    if should_await_refusal(rate_limit_class):
        return STATE_REFUSED_AWAITABLE
    if rate_limit_class == 'hard_quota':
        return STATE_REFUSED_HARD
    return STATE_REFUSED_UNKNOWN


def recover_causes_from_caps(
    refused_causes: dict[str, str] | None,
    refusal_size_caps: dict[str, str] | None,
) -> dict[str, str]:
    """Return the cause map, recovering a lost ``size`` cause from a surviving cap.

    A cap is only ever produced for a SIZE refusal, so a bot carrying a cap but no
    cause means the cause overlay was lost in transport. That is a reachable state, not
    a hypothetical: the two travel as SEPARATE CLI flags, and the barrier's contract
    lets either default to empty independently when a producer field is absent or
    malformed.

    Recovering the cause from the cap is the fail-CLOSED direction. Without it the bot
    silently resolves to a TEMPORAL member and is offered a wait for a diff-size
    ceiling — the exact non-option the structural member exists to remove, re-entered
    through a transport failure.

    The inference is ONE-DIRECTIONAL and non-overriding:

    - ``setdefault`` never overrides an observed cause, so a positively-reported
      ``quota`` stays ``quota``.
    - A cause with no cap infers NOTHING. That direction would invent a ceiling, which
      is precisely what the unknown-cap discipline exists to prevent.

    Shared by :func:`check_completeness` and :func:`check_deficit` rather than inlined
    in one. The recovery CHANGES which member a bot resolves to, so a command that
    skipped it would report a different state for the same refusal — the cross-command
    disagreement this module forbids in as many words, arriving through the very branch
    added to prevent a different one.
    """
    recovered = dict(refused_causes or {})
    for bot in refusal_size_caps or {}:
        recovered.setdefault(bot, CAUSE_SIZE)
    return recovered


def classify_bot(
    bot: str,
    proven_participants: dict[str, str],
    has_findings: bool,
    in_progress: set[str],
    refused: set[str],
    stale_participants: set[str] | None = None,
    not_triggered: bool = False,
    declined: set[str] | None = None,
    refused_causes: dict[str, str] | None = None,
    unrecognised_refusal: set[str] | None = None,
    finished_review_bots: set[str] | None = None,
) -> str:
    """Return the single state ``bot`` resolves to.

    The branches are evaluated in evidence-strength order, so exactly one state is
    assigned. Proven participation is checked FIRST, with ONE exception: participation
    the producer itself reports as NOT covering the merge candidate
    (``stale_participants``) does not outrank a refusal or a decline observed in the
    same fetch. A refusal names a reason the bot will not review THIS candidate, while
    a review at an earlier head says nothing about the tree being merged — positive
    evidence about a different tree is not evidence about this one. Participation that
    DOES cover the merge candidate still outranks both, because that review is exactly
    what the quorum asks for and a later quota notice about a redundant re-trigger does
    not contradict it. The same ordering logic settles the refusal-outranks-stale edge:
    a bot that has a stale publish AND a refusal is classified refused, because the
    refusal is the NEWER and more actionable signal — it names a reason the bot will not
    review now, whereas a stale publish only says the last review predates this HEAD, and
    the two call for different remedies (wait out or accept the refusal vs re-trigger).

    - **``participated``** — proven participant that filed at least one finding.
    - **``participated_but_empty``** — proven participant that filed none. It did
      its pass and had nothing actionable to say; accounted-for, never a failure.
    - **``refused_structural`` / ``refused_awaitable`` / ``refused_hard`` /
      ``refused_unknown``** — the bot published a refusal. Which member is decided by
      :func:`_refusal_state`, which maps the bot's registry three-valued
      ``rate_limit_class`` BY DEFAULT (``awaitable_window`` reopens on its own,
      ``hard_quota`` does not, and ``unknown`` is a declared ignorance that is neither,
      never collapsed into ``refused_hard``) and applies TWO overrides on top of that
      default: a refusal NO recognition arm could read resolves ``refused_unknown``,
      and an observed ``cause`` of ``size`` resolves ``refused_structural``. Both
      overrides are per-refusal observations, so they outrank a class declared per bot.
      No bot-name literal.
    - **``declined``** — the bot was asked to review the merge candidate and answered
      without producing a review of it (an incremental-review decline; what the
      verdict rests on is stated once in ``bot-participation-contract.md``
      § "Detecting a decline"). Checked after the refusal branches — a refusal
      is the more specific "will not review now" signal — and before ``participated_stale``,
      because a decline says the bot answered *this* re-review request without
      reviewing, which is a fresher and more actionable signal than a review that
      merely predates this HEAD. Unproven and blocking, but the remedy is to accept the
      decline, not to re-trigger a bot that already declined this commit.
    - **``participated_stale``** — the producer admitted the bot's comment as
      evidence (what admission requires is stated once in
      ``bot-participation-contract.md`` § "Evidence taxonomy", which carries both
      conjuncts — the declared publish shape and, where gated, that shape's content
      marker), but the currency test failed: the currency ledger — the sole source that test
      reads — anchors the comment to a commit that is not the merge candidate, or the
      comment's own evidence names a commit that is not the merge candidate, so the
      review it proves predates this HEAD. A moved ``updated_at`` is not a currency fact
      and credits nothing. Unproven and therefore blocking, but the remedy is to
      re-trigger a re-review — the opposite of ``absent``, where there is no review to
      refresh. A bot declaring ``review_complete_after_handling`` does not land here on
      that strength: the stale evidence IS a qualifying review on record, so the bot is
      classified ``participated`` / ``participated_but_empty`` and needs no later
      review, while its pending findings still block through the triage arm.
    - **``in_progress``** — the bot's review is still running.
    - **``unregistered_kind``** — the configured token matches no member of the live
      registry kind set, so no reviewer answers to this name and none ever could:
      participation is keyed by a ``bot_kind`` derived from the author login, and this
      token is outside that codomain. A refinement of ``absent`` keyed to the
      CONFIGURATION rather than to an observation, checked after every observation
      branch so a token that is unregistered yet observed still reports what was
      observed. Unproven and blocking exactly as ``absent`` is, but its remedy is to
      FIX THE NAME rather than to chase the reviewer.
    - **``not_triggered``** — PR-wide: no ``pull_request``-event workflow run exists
      for this PR at all, so NO bot could have published and this bot's silence
      says nothing about this bot. A refinement of ``absent`` rather than a sibling
      — hence the last branch before it — whose remedy is to trigger the review
      rather than to escalate a reviewer that was asked and did not answer.
    - **``absent``** — no evidence of any kind. The fail-closed default, which is
      also where a bot declaring NO evidence shape necessarily lands, since it can
      never be proven a participant.
    """
    # Participation that the producer reports as NOT covering the merge candidate
    # (``stale_participants``) is not evidence about this candidate: it names a
    # review of an earlier head. A refusal or decline observed is the bot's own,
    # NEWER statement that it will not review the candidate now, so it outranks
    # that stale participation — the PLAN-LB-26 false green, where an older-head
    # review and a current-head quota refusal resolved ``participated``.
    #
    # PARTICIPATION THAT DOES COVER THE CANDIDATE STILL WINS. A review of the exact
    # tree being merged is the evidence the quorum exists to obtain, and a later
    # quota notice about a redundant re-trigger does not contradict it.
    #
    # THE DONE RULE OUTRANKS THE REFUSAL. A flagged bot whose FINISHED review the
    # producer reports, and whose only review evidence is stale (an earlier head), is
    # done: a later refusal is a statement about a request it no longer owes, so it
    # must not re-block the quorum. Pending findings still block through the triage
    # arm of ``check_completeness``, and a flagged bot with NO finished review keeps
    # every refusal arm below.
    if (
        bot not in proven_participants
        and bot in (stale_participants or set())
        and bot_registry.review_complete_after_handling(bot)
        and bot in (finished_review_bots or set())
    ):
        return STATE_PARTICIPATED if has_findings else STATE_PARTICIPATED_BUT_EMPTY
    participation_is_current = bot in proven_participants and bot not in (stale_participants or set())
    refusal_observed = bot in refused or bot in (unrecognised_refusal or set())
    if refusal_observed and not participation_is_current:
        return _refusal_state(
            bot_registry.rate_limit_class(bot),
            (refused_causes or {}).get(bot),
            bot in (unrecognised_refusal or set()),
        )
    if bot in (declined or set()) and not participation_is_current:
        return STATE_DECLINED
    if bot in proven_participants:
        return STATE_PARTICIPATED if has_findings else STATE_PARTICIPATED_BUT_EMPTY
    # An unrecognised refusal is a refusal OBSERVATION in its own right, so it enters
    # this branch on equal footing with ``refused``. It cannot be gated behind
    # ``bot in refused``: the producer reports the two sets DISJOINTLY — "an
    # unrecognised one names no bot in refused_bots" (``github_pr.cmd_fetch_findings``)
    # — precisely so a refusal nobody could read stays distinguishable from one that
    # was read. Gating on ``refused`` alone therefore made the override unreachable in
    # the ONLY case it exists for: a bot whose sole refusal no arm could read fell
    # through to ``absent``, which this contract names as "the exact conflation that
    # let a PR with two refusing required bots report a complete review".
    if refusal_observed:
        return _refusal_state(
            bot_registry.rate_limit_class(bot),
            (refused_causes or {}).get(bot),
            bot in (unrecognised_refusal or set()),
        )
    if bot in (declined or set()):
        return STATE_DECLINED
    if bot in (stale_participants or set()):
        # A bot declaring ``review_complete_after_handling`` is DONE once a qualifying
        # review of this pull request is on record: the producer admits the comment as
        # evidence AND reports the bot in ``finished_review_bots`` — a formal review
        # record, or a summary marker that is readable, ``kind: reviewed`` and names a
        # covered commit. Both halves are required: ``stale_participation_bots`` also
        # carries marker-bearing comments that are NOT finished reviews (an unreadable
        # payload, a non-``reviewed`` kind, a marker naming no commit), and treating one
        # of those as done would complete the quorum on a review that never finished.
        # Pending findings still block through the ``triage_ran`` arm below. The done
        # check itself runs BEFORE every refusal and decline branch above, so a
        # finished review's bot that refuses a REDUNDANT later request is still done.
        # This branch is reached only by a bot the caller did not report in
        # ``finished_review_bots`` — either it has no finished review, or the caller
        # omitted that observation — and it reports the plain stale state.
        return STATE_PARTICIPATED_STALE
    if bot in in_progress:
        return STATE_IN_PROGRESS
    # Evaluated AFTER every observation branch and BEFORE the two absence branches,
    # and the position is the whole contract. A registry-membership test is a fact
    # about the NAME, not about the reviewer, so it must never displace something the
    # run actually observed: a token that is unregistered yet somehow observed
    # participating, refusing, or still running reports THAT, because an observation
    # is evidence and a membership test is not. Hoisting this above them would erase
    # real evidence on the strength of a config lookup.
    #
    # Below the observations but above ``not_triggered`` / ``absent`` because it is a
    # refinement of the same silence those two describe, and the more specific one:
    # when nothing was observed, "no reviewer answers to this name" says strictly more
    # than "nobody answered", and it is the only one of the three whose remedy is to
    # edit the configuration. ``bot_kinds()`` is consumed as-is — no accessor is added
    # here, so a reviewer added or removed in a standards doc changes this test with no
    # edit to this module.
    if bot not in bot_registry.bot_kinds():
        return STATE_UNREGISTERED_KIND
    # Last branch before the fallthrough: every earlier state is POSITIVE evidence
    # about this specific bot, and a PR-wide "nothing ran" must never override an
    # observation that something did. Placing it here means no existing verdict
    # moves — only what would otherwise have been ``absent`` is refined.
    if not_triggered:
        return STATE_NOT_TRIGGERED
    return STATE_ABSENT


def compose_review_state_summary(bot_states: list[dict]) -> str:
    """Render the reviewer-state distribution as a compact one-line summary (D3).

    Turns the ``bot_states`` classification into a short, comma-separated tally of
    the non-zero buckets in :data:`_STATE_SUMMARY_BUCKETS` — ``"3 refused"``,
    ``"1 reviewed, 2 empty"``, ``"2 empty, 1 refused"`` — so a reader of
    ``display_detail`` can tell *reviewed-and-clean* from *nobody-reviewed*, which a
    bare ``N comment(s) found`` cannot. ``"0 comment(s) found"`` is the identical
    string for a clean 27-file review and for a run where no reviewer produced any
    content; appended, ``"3 empty"`` versus ``"3 refused"`` separates them.

    Returns ``''`` when ``bot_states`` is empty. An empty roster (no required and no
    optional bot) has nothing to distribute, and inventing a bucket there would be a
    claim about reviewers that were never configured — the empty string is the honest
    value, and the caller simply appends nothing.
    """
    counts: dict[str, int] = {}
    for record in bot_states:
        state = record.get('state', '')
        counts[state] = counts.get(state, 0) + 1
    parts: list[str] = []
    for label, states in _STATE_SUMMARY_BUCKETS:
        total = sum(counts.get(s, 0) for s in states)
        if total:
            parts.append(f'{total} {label}')
    return ', '.join(parts)


def assess_deficit(
    reviewers: list[dict],
    required_bots: list[str] | set[str],
    min_deficit: int = 1,
) -> dict:
    """Report whether a REQUIRED reviewer under-produced against a real baseline (D2).

    This is an OBSERVABILITY signal about reviewer QUALITY — a bug report about the
    reviewer, never a merge verdict and never a participation verdict. It gates
    nothing: a reviewer that produced a result satisfies participation and the merge
    decision regardless of what this reports, so the envelope carries
    ``proves: reviewer_quality_only`` and ``gates_merge: false`` in as many words.
    Turning it into a gate would block a merge on a third party's output.

    Args:
        reviewers: one record per reviewer, ``{bot_kind, reviewed: bool,
            finding_count: int}``. ``reviewed`` is the reviewed-at-all predicate (a
            proven publish shape against the merge candidate — the
            :data:`_REVIEWED_STATES` membership); ``finding_count`` is the number of
            filed ``pr-comment`` findings attributed to the reviewer. It is the FILED
            count, never a raw comment count: the producer already collapsed noise,
            refusals and duplicates, and one reviewer's findings can arrive across
            several review bodies, so counting bodies or raw comments is wrong in both
            directions.
        required_bots: the bot kinds designated ``required``; a reviewer NOT in this
            set is an optional / baseline reviewer.
        min_deficit: the smallest baseline-minus-required gap that counts as a
            deficit (default 1 — a required reviewer that reviewed yet produced
            strictly fewer findings than a baseline reviewer that reviewed the same
            diff).

    Returns:
        A dict carrying ``verdict`` (:data:`DEFICIT_DEFICIT` / :data:`DEFICIT_CLEAN`
        / :data:`DEFICIT_UNASSESSABLE`), the non-gating disclaimers, and the
        populations every figure was computed over — ``baseline_reviewers`` (the
        non-required reviewers that reviewed), ``baseline_max`` (the highest baseline
        finding count), ``required_reviewed`` (the required reviewers that reviewed),
        and ``deficit_reviewers`` (one ``{bot_kind, findings, deficit}`` record per
        under-producing required reviewer).

    Verdict rules — the baseline is what makes a deficit assessable:

    - **unassessable** — NO non-required reviewer reviewed the diff, so there is no
      baseline to compare against and the run is evidence neither way. A required
      reviewer that produced nothing on a diff nothing else reviewed is not proof of
      under-production. This is the companion of the ``0 : 0`` guard: when every
      other reviewer refused, nothing reviewed the diff besides the required bot.
    - **clean** — a baseline exists AND no required reviewer that reviewed produced
      at least ``min_deficit`` fewer findings than the baseline's best. ``0 : 0``
      against a real baseline (a baseline reviewer reviewed and found nothing; the
      required reviewer found nothing) lands here, never in ``deficit``.
    - **deficit** — a baseline exists AND at least one required reviewer that
      reviewed produced at least ``min_deficit`` fewer findings than the baseline's
      best. Reported as a reviewer-quality bug about that required reviewer.
    """
    required_set = set(required_bots)
    baseline = [r for r in reviewers if r.get('bot_kind') not in required_set and r.get('reviewed')]
    baseline_max = max((int(r.get('finding_count') or 0) for r in baseline), default=0)
    required_reviewed = [r for r in reviewers if r.get('bot_kind') in required_set and r.get('reviewed')]

    deficit_reviewers: list[dict] = []
    if not baseline:
        verdict = DEFICIT_UNASSESSABLE
    else:
        for r in required_reviewed:
            count = int(r.get('finding_count') or 0)
            gap = baseline_max - count
            if gap >= min_deficit:
                deficit_reviewers.append({'bot_kind': r.get('bot_kind'), 'findings': count, 'deficit': gap})
        verdict = DEFICIT_DEFICIT if deficit_reviewers else DEFICIT_CLEAN

    return {
        'status': 'success',
        'verdict': verdict,
        # Machine-readable restatement of the ceiling: this signal is about reviewer
        # quality and moves no gate. A consumer cannot read it as a merge verdict
        # without ignoring a field that says otherwise.
        'proves': 'reviewer_quality_only',
        'gates_merge': False,
        'baseline_reviewers': sorted(str(r.get('bot_kind') or '') for r in baseline),
        'baseline_max': baseline_max,
        'required_reviewed': sorted(str(r.get('bot_kind') or '') for r in required_reviewed),
        'deficit_reviewers': deficit_reviewers,
    }


#: The originating PR, stamped by the producer as the FIRST ``detail`` line of every
#: ``pr-comment`` finding it files, and read back from there by plan-scoped consumers.
#:
#: ⛔ **The PR number lives in ``detail``, not in a field of its own, and that is a
#: decided schema question — not an accident of history.** ``detail`` is the
#: producer's structured record for a finding: one ``key: value`` line per fact
#: (kind, author, thread, comment, path, line, edit term), and the PR is one more
#: line in it. A first-class column would have to be a SECOND copy of a fact the
#: producer already writes, and two copies of one fact drift: the wire shape
#: (``add_finding``) would have to grow a parameter every caller must remember, and
#: ``post_responses`` already routes on the ``detail`` extraction, so a store could
#: carry a field saying PR 5 beside a detail line saying PR 3 with nothing to say
#: which one a consumer should believe. The extraction is anchored to the START of
#: the whole detail string and admits digits only — the producer's own shape — so a
#: ``pr_number:`` line appearing later in text a future producer appends cannot be
#: read as the origin. ``github_pr._PR_NUMBER_DETAIL`` is the same recogniser on the
#: producer side; the parity suite asserts the two agree.
_FINDING_PR_NUMBER = re.compile(r'\Apr_number:[ \t]*(?P<id>[0-9]+)[ \t]*(?:\n|\Z)')


def finding_pr_number(finding: dict) -> str:
    """Return the PR a stored ``pr-comment`` finding was filed for, or ``''``.

    ``''`` means the row carries no readable PR — a finding written before the
    producer stamped one, or one whose ``detail`` is not the producer's shape. It is
    NEVER read as "belongs to the PR being asked about": that inference is what let a
    plan's older PRs satisfy the current one's stored-finding presence check.
    """
    match = _FINDING_PR_NUMBER.match(str(finding.get('detail') or ''))
    return match.group('id') if match else ''


def _is_unanswered(row: dict) -> bool:
    """Report whether ``row`` carries a disposition that never reached its provider.

    A finding is ANSWERED once its disposition has been transmitted, and the RESPOND
    pass records that with the ``responded`` marker in the same unit of work as the
    send. So a row that is no longer ``pending``, carries a rationale, and holds no
    marker holds a decided answer nobody posted: the reviewer is still looking at an
    unanswered comment. It is not a failure of THIS read — it is the set a
    close-and-reopen leaves behind, because the PR it must be answered on is no longer
    the PR the run responds to.

    Two populations are deliberately NOT counted, because neither can be delivered by
    the one path that answers this set:

    - a ``pending`` row — no disposition exists yet, so nothing could have been
      transmitted;
    - a terminal row with no ``resolution_detail`` — there is nothing to say, so the
      respond pass would report ``no_resolution_detail`` on every attempt and never
      stamp the marker. Counting it would hold the verdict on a remedy no pass can
      perform, and an unfixable block is how a gate stops being trusted. Such a row is
      still NAMED by ``foreign_stored_finding_ids``; it is the operator who records a
      rationale, after which the next pass transmits it.
    """
    resolution = str(row.get('resolution') or '')
    if not resolution or resolution == 'pending':
        return False
    if not str(row.get('resolution_detail') or '').strip():
        return False
    return not row.get('responded')


def _scope_findings(findings: list[dict], pr_number: int | None) -> dict:
    """Partition a plan's ``pr-comment`` findings by the PR they belong to.

    The findings store is PLAN-scoped, not PR-scoped, so a plan that iterates over
    several pull requests keeps every earlier PR's findings. A consumer asking about
    the current PR must see only that PR's rows, or an older review reads as evidence
    about a head it never saw — the defect this partition removes.

    Three populations, and only one of them is a judgement call:

    - a row whose PR IS ``pr_number`` joins;
    - a row whose PR is some OTHER number is foreign and is dropped — the caller is
      asking about one PR, and another PR's review says nothing about it;
    - a row with NO number is LEGACY (written before the producer stamped one). It
      joins only when the store cannot be shown to span more than one PR. The known
      population is the distinct numbers the rows DO carry plus ``pr_number`` itself: a
      store holding only PR 5's rows while PR 5 is asked about has one PR, so its legacy
      rows are that PR's; a store holding PR 4's rows while PR 5 is asked about spans
      two, so its legacy rows are reported as ``unscoped`` rather than assigned. On a
      multi-PR store only a ``pending`` legacy row is reported: a resolved or rejected
      legacy row has already been dispositioned, so it can neither hide a pending
      finding nor decide this merge.

    ⚠ **The test is the STORE's evidence, not a plan-level PR registry — and no such
    registry exists** (``manage-status`` carries no PR field). A plan whose every legacy
    row belongs to a *different* PR therefore reads as single-PR and joins, which is the
    fail-open direction. It is the only reachable reading: the alternative — treating
    every legacy row as unscoped — would drop the genuinely single-PR plan's findings,
    which is the behaviour this scoping must preserve. Both producers have stamped the
    PR since the field existed, so the population it affects is the pre-stamp tail of a
    plan that has since worked a second PR.

    ⛔ **Unscoped is REPORTED, never joined silently.** A PENDING legacy row on a
    multi-PR plan is a real finding nobody can place, and assigning it to the current PR
    is exactly the silent join this function exists to stop. It travels back as its hash
    id so the caller's envelope names it and an operator can act on it.

    ``pr_number is None`` means the caller asked no PR-scoped question at all: every
    row joins, and the scope is reported as ``unscoped`` so a reader can see the read
    was not scoped rather than inferring that it was.

    ⛔ **A foreign row is named, never only counted.** A plan that closed a pull
    request and opened a replacement to re-request a review re-binds its PR number, so
    every finding filed for the replaced PR becomes foreign in one step. Counting them
    alone let the step report a non-zero figure and still read as handled while five
    answered findings reached nobody. Each foreign row therefore travels back as
    ``{hash_id, pr_number, unanswered}``: the id is what a later pass answers it by, the
    PR is where it must be answered, and ``unanswered`` (see :func:`_is_unanswered`)
    says whether a disposed answer is still waiting for a provider.
    """
    if pr_number is None:
        return {
            'joined': list(findings),
            'foreign_count': 0,
            'foreign': [],
            'unscoped': [],
            'known_prs': sorted({finding_pr_number(row) for row in findings} - {''}),
            'scope': 'unscoped',
        }
    current = str(pr_number)
    joined: list[dict] = []
    legacy: list[dict] = []
    foreign: list[dict] = []
    for row in findings:
        row_pr = finding_pr_number(row)
        if not row_pr:
            legacy.append(row)
            continue
        if row_pr == current:
            joined.append(row)
        else:
            foreign.append(
                {
                    'hash_id': str(row.get('hash_id') or ''),
                    'pr_number': row_pr,
                    'unanswered': _is_unanswered(row),
                }
            )
    known_prs = sorted({finding_pr_number(row) for row in findings} - {''} | {current})
    legacy_join = len(known_prs) <= 1
    if legacy_join:
        joined.extend(legacy)
        unscoped: list[str] = []
    else:
        # Only a PENDING legacy row can still decide this merge. A resolved or
        # rejected legacy row has already been dispositioned, so it cannot hide a
        # pending finding — reporting it unscoped would refuse a merge the store
        # does not hold a finding against. It is neither joined (its PR is
        # unknown) nor reported as ambiguous.
        unscoped = [str(row.get('hash_id') or '') for row in legacy if row.get('resolution') == 'pending']
    return {
        'joined': joined,
        'foreign_count': len(foreign),
        'foreign': foreign,
        'unscoped': unscoped,
        'known_prs': known_prs,
        'scope': 'pr',
    }


def _read_pr_comment_findings(plan_id: str, pr_number: int | None = None) -> dict:
    """Read the plan's ``pr-comment`` findings, or return this module's error envelope.

    Returns the successful query payload (whose ``findings`` key the caller may
    then subscript) or an envelope in the shape :func:`_emit_toon` renders —
    ``status: error`` plus ``error`` and ``detail``, with no verdict field, which
    the caller reads as an UNKNOWN verdict.

    ``pr_number`` scopes the read to ONE pull request: the returned ``findings`` are
    that PR's rows, and the payload also carries ``store_scope``
    (``pr``/``unscoped``), ``unscoped_stored_findings`` (the count of rows that could
    belong to any of several PRs) and ``unscoped_stored_finding_ids``. It also names
    the rows it EXCLUDED rather than only counting them: ``foreign_stored_findings``
    (the count), ``foreign_stored_finding_ids`` (every excluded row) and
    ``foreign_unanswered_rows`` (the excluded rows that carry a rationale no provider
    received, each as ``{hash_id, pr_number, unanswered}``).
    Omitted, every row joins and the scope says so — see :func:`_scope_findings` for
    the partition and for why an unplaceable row is reported rather than assigned.

    TWO failure modes, kept apart because they name different faults with
    different remedies:

    * a raised ``OSError`` / ``ValueError`` — an unreadable or malformed store —
      is this module's own ``load_failure``;
    * a REFUSED query — ``manage-findings`` resolved no store for the plan at all,
      because ``plans/{plan_id}/`` is not under the root it resolved — is
      re-published with the store's own ``findings_store_unresolved`` code and its
      own message, so one unreached store produces ONE error code across the whole
      pipeline instead of one per consumer. The refusal payload carries no
      ``findings`` key, so subscripting it unconditionally raised
      ``KeyError('findings')``: a traceback naming a dict key rather than the
      absent plan directory that caused it.

    ⛔ Neither failure is ever answered with an empty finding list. An empty list
    resolves every required bot to ``absent`` and would render a store nobody read
    as a confident "nobody reviewed" — a verdict about reviewers derived from a
    substrate that was never reached.
    """
    try:
        result = query_findings(plan_id, finding_type='pr-comment')
    except (OSError, ValueError) as exc:
        return {
            'status': 'error',
            'error': 'load_failure',
            'detail': f'Failed to load findings store: {exc}',
        }
    refusal = as_unresolved_store_error(result)
    if refusal is not None:
        return refusal
    scoped = _scope_findings(list(result.get('findings') or []), pr_number)
    return {
        **result,
        'findings': scoped['joined'],
        # The scope DISCRIMINATOR, carried unconditionally: a consumer must be able to
        # tell a read that was scoped to one PR from one that was not, because the two
        # answer the same question with different evidence.
        'store_scope': scoped['scope'],
        'foreign_stored_findings': scoped['foreign_count'],
        'foreign_stored_finding_ids': [row['hash_id'] for row in scoped['foreign']],
        'foreign_unanswered_rows': [row for row in scoped['foreign'] if row['unanswered']],
        'unscoped_stored_findings': len(scoped['unscoped']),
        'unscoped_stored_finding_ids': scoped['unscoped'],
        'known_stored_prs': scoped['known_prs'],
    }


def guard_disposition(
    bot_states: list[dict[str, str]],
    required_bots: list[str],
    refusal_causes: list[dict[str, str]] | None = None,
    measured_diff_size: str = '',
) -> dict:
    """Decide what the participation guard DOES with an unproven required bot.

    The guard's default is a loop back into FIND: an un-surfaced review may still
    arrive, so the step re-enters the FIND pipeline and waits. That default is wrong
    for exactly one member. A required bot on ``refused_structural`` refused because
    the DIFF is over a ceiling its own notice stated, so no loop-back and no wait can
    change its answer — a point the guard text makes in as many words.

    ``refused_structural`` therefore escalates instead, with Branch 0's envelope and
    Branch 0's option set (split the diff, or accept the gap under a recorded merge
    authorization; never a wait, never a demotion). The decision is made HERE, from
    the states the predicate just classified, rather than re-derived by a reader of
    the document: the refusal can be observed on EITHER surface — a rate-limit notice
    carrying a ``size`` cause, or a ``refused_causes`` entry the findings fetch
    reported — and both reach this one verdict through the same classification.

    ⛔ **The knob is not an input, and that is the point.** ``review_rate_window_await``
    arms the rate-limit RECOVERY sequence; it says nothing about whether a structural
    refusal is answerable. Taking it as a parameter would make this decision
    configurable, which is the defect: with the knob off, a structural refusal would
    loop back forever on a project that had merely turned the *temporal* wait off.

    Only a REQUIRED bot escalates. An optional bot's refusal never holds the step
    open, so escalating one would put a decision the operator does not need in front
    of them.

    Returns ``{'action': 'loop_back'}`` when no required bot refused structurally, or
    the escalation record naming the bot, its cause, the ceiling its notice stated
    (``unknown`` when it stated none), the measured diff size (``unknown`` when
    unmeasured) and the option set the operator may pick from.
    """
    required = set(required_bots)
    caps = {record['bot_kind']: record.get('cap') or '' for record in refusal_causes or []}
    # EVERY unproven required bot travels with the escalation, not only the one that
    # refused structurally. Accepting the gap authorizes past all of them, so a prompt
    # naming only the refusing bot would let an operator accept an absence they were
    # never shown — the same rule the pre-merge barrier's structural prompt states.
    unproven = [
        record['bot_kind']
        for record in bot_states
        if record['bot_kind'] in required and record['state'] in _UNPROVEN_STATES
    ]
    for record in bot_states:
        bot = record['bot_kind']
        if record['state'] != STATE_REFUSED_STRUCTURAL or bot not in required:
            continue
        return {
            'action': GUARD_ACTION_ESCALATE_ASK,
            'reason': STATE_REFUSED_STRUCTURAL,
            'bot_kind': bot,
            'refusal_cause': CAUSE_SIZE,
            # The bot's DECLARED rate-limit class travels with the escalation because
            # the ``refusal_structural`` envelope shape carries ``refusal_class``, and
            # this path has no other source for it. It is reported, never consulted: the
            # ceiling on the diff, not the class, is what selected this route.
            'refusal_class': bot_registry.rate_limit_class(bot),
            'cap': caps.get(bot) or 'unknown',
            'measured_diff_size': measured_diff_size or 'unknown',
            'prompt_options': list(GUARD_STRUCTURAL_OPTIONS),
            'unproven_bots': unproven,
        }
    return {'action': GUARD_ACTION_LOOP_BACK}


def check_completeness(
    plan_id: str,
    required_bots: list[str],
    optional_bots: list[str] | None = None,
    triage_ran: bool = False,
    participated_bots: dict[str, str] | None = None,
    in_progress_bots: list[str] | None = None,
    refused_bots: list[str] | None = None,
    stale_participation_bots: list[str] | None = None,
    declined_bots: list[str] | None = None,
    not_triggered: bool = False,
    refused_causes: dict[str, str] | None = None,
    refusal_size_caps: dict[str, str] | None = None,
    measured_diff_size: str = '',
    unrecognised_refusal_bots: list[str] | None = None,
    pr_number: int | None = None,
    finished_review_bots: list[str] | None = None,
) -> dict:
    """Classify each bot's PARTICIPATION against the plan's ``pr-comment`` findings store.

    This proves participation, never review quality — see the module docstring.

    Args:
        plan_id:           Plan identifier (used to resolve the findings store).
        required_bots:     The bot kinds whose participation is REQUIRED, in
                           caller order. These — and only these — form the quorum.
                           An empty list is a valid configured state (nothing to
                           await → ``participation_complete: true``).
        optional_bots:     The bot kinds whose participation is OPTIONAL. They are
                           classified and reported for visibility but NEVER gate
                           the verdict — an optional bot's silence is not a
                           failure. ``None`` (default) means none.
        triage_ran:        Whether the dispatcher-owned unified triage has already
                           run. ``False`` (default — the FIND-only step) treats a
                           ``pending`` finding as the expected awaiting-triage
                           state that does NOT block (only unproven bots block).
                           ``True`` treats a still-``pending`` finding as a real
                           incompleteness.
        participated_bots: The EVIDENCE-TYPED participation map (``bot_kind`` ->
                           ``evidence_kind``) from ``github_pr fetch_findings``,
                           already filtered to admissible publish shapes by
                           :func:`parse_participation`. Unqualified presence is
                           NOT accepted — only a declared publish shape proves
                           participation, which is what keeps a body-derived
                           signal from discharging a review obligation.
        in_progress_bots:  Bots whose review is still running (completion check
                           not yet terminal) when the poll budget expired.
        refused_bots:      Bots observed publishing a refusal notice. The refusal
                           STATE defaults to each bot's registry
                           ``rate_limit_class`` and is displaced by the two
                           per-refusal overrides (``refused_causes`` /
                           ``unrecognised_refusal_bots``); the caller supplies only
                           the observations, never the classification.
        unrecognised_refusal_bots:
                           Bots whose refusal NO arm of the recognition stack could
                           READ, from ``github_pr fetch_findings``'s
                           ``unrecognised_refusal[]``. They resolve to
                           ``refused_unknown`` regardless of declared
                           ``rate_limit_class`` — one of the two overrides of the
                           class mapping, and the one consulted SECOND, since a
                           positively-read ``size`` cause outranks it. Load-bearing
                           rather than cosmetic: without it a
                           CodeRabbit unrecognised refusal renders
                           ``refused_awaitable``, asserting a reset window nobody
                           observed and steering the operator to wait on a notice no
                           layer could parse.
        stale_participation_bots:
                           Bots whose observed comment was already admissible
                           evidence — a declared ``participation_evidence`` publish
                           shape, carrying that shape's declared content marker
                           where one is declared — but failed the
                           ``participation_requires_update`` currency test, as
                           reported by ``github_pr fetch_findings``'s
                           ``stale_participation_bots[]``. They resolve to
                           ``participated_stale`` — unproven and blocking, but whose
                           remedy is a re-review trigger rather than the
                           non-participation escalation ``absent`` calls for. A bot
                           declaring ``review_complete_after_handling`` does NOT land
                           there on a review on record: that review completes it, so
                           it resolves ``participated`` / ``participated_but_empty``
                           and its pending findings still block through the triage
                           arm. The
                           producer already subtracted the proven set, so a bot with
                           one stale and one fresh comment never arrives here.
        declined_bots:     Bots that were asked to review the merge candidate (a
                           re-review was triggered) and answered WITHOUT producing a
                           review of it — an incremental-review decline, observed as a
                           re-review ``matched: true`` with ``head_sha_verified:
                           false``. They resolve to ``declined`` — unproven and
                           blocking exactly as ``participated_stale`` is, but whose
                           remedy is to accept the decline, since re-triggering a bot
                           that already declined this commit produces another decline.
                           Distinct from ``refused_bots`` (an explicit rate-limit /
                           quota / size notice) and from ``stale_participation_bots``
                           (a review that exists but predates the merge candidate).
        not_triggered:     PR-WIDE observable: ``True`` when no
                           ``pull_request``-event workflow run exists for this PR,
                           as reported by ``github_pr pull_request_runs`` /
                           ``ci checks pull-request-runs``. A single bool rather
                           than a per-bot set, because the condition holds for
                           every bot at once. It refines what would otherwise be
                           ``absent`` and overrides no positive observation.
        pr_number:         The pull request this verdict is about. Supplying it scopes
                           the store read to THAT PR's findings, so an earlier PR's
                           review of this plan cannot be credited as this PR's (the
                           stored findings are plan-scoped, and a plan can iterate over
                           several PRs). Omitted, every row joins and the payload says
                           ``store_scope: unscoped``. See :func:`_scope_findings`.

    Returns:
        Dict with the TOON-serialisable fields ``status``,
        ``participation_complete``, ``proves`` (always ``participation_only`` — the
        machine-readable form of the ceiling), ``pending_bots``, ``unproven_bots``,
        ``bot_states`` (one ``{bot_kind, state}`` record per classified bot), and
        ``known_bot_kinds`` (the live registry kind set every configured token was
        checked against — the ADR-019 coverage discriminator for that membership
        test, always carried here and rendered only when a token failed it).

        ``bot_states`` spans required ∪ optional and assigns exactly one state per
        bot. ``unproven_bots`` is the subset whose state leaves participation
        unproven — the members of ``_UNPROVEN_STATES`` (``absent`` /
        ``in_progress`` / any of the four refusal members / ``participated_stale`` /
        ``declined`` / ``not_triggered`` / ``unregistered_kind``);
        ``pending_bots`` is the subset carrying an untriaged finding. Both span
        required ∪ optional for visibility, but only the REQUIRED subset gates
        ``participation_complete`` on the bot axis, and only ``pending``'s contribution
        additionally depends on ``triage_ran``.

        ``foreign_unanswered_finding_ids`` (with ``foreign_unanswered_finding_rows``,
        each naming the PR the row must be answered on) is the OTHER thing that gates
        ``participation_complete``, in both ``triage_ran`` modes: a finding filed for
        ANOTHER pull request that holds
        a decided answer with a rationale that no provider received is unhandled
        wherever it came from, so a run that closed and re-opened its PR cannot report a
        handled step over one. A foreign row with no rationale is NAMED (by
        ``foreign_stored_finding_ids``) but does not gate, because no respond pass can
        deliver an answer nobody wrote — see :func:`_is_unanswered`.

        ``guard_action`` is what the guard DOES with the bot states it classified, decided
        here so no document has to re-derive it: ``{'action': 'loop_back'}`` for the
        ordinary unproven verdict, or the ``refused_structural`` escalation record when a
        REQUIRED bot refused because the diff is over a ceiling — see
        :func:`guard_disposition`. It is derived from ``bot_states`` ALONE, so it says
        nothing about the second cause of a ``false`` verdict: a foreign-unanswered
        finding is not a bot state, and ``loop_back`` beside one means "await the bot",
        which cannot deliver it. The foreign fields below are that cause's own signal.

        On an unreadable findings store returns the ``_emit_toon`` error-branch
        payload ``{'status': 'error', 'error': 'load_failure', 'detail': ...}``,
        and on a store ``manage-findings`` never reached the refusal it publishes
        (``error: findings_store_unresolved``), instead of raising — so the caller
        renders a structured error and exits non-zero. See
        :func:`_read_pr_comment_findings` for why neither is answered with an
        empty finding list.
    """
    read = _read_pr_comment_findings(plan_id, pr_number)
    if read['status'] != 'success':
        return read
    findings = read['findings']

    proven = dict(participated_bots or {})
    in_progress = set(in_progress_bots or [])
    refused = set(refused_bots or [])
    stale = set(stale_participation_bots or [])
    declined = set(declined_bots or [])
    unrecognised = set(unrecognised_refusal_bots or [])
    required_set = set(required_bots)
    # Required first, then the optional bots not already listed as required, so
    # the reported lists read in a stable, caller-meaningful order.
    classified = list(required_bots) + [b for b in (optional_bots or []) if b not in required_set]

    caps_in = dict(refusal_size_caps or {})
    causes_in = recover_causes_from_caps(refused_causes, caps_in)

    bot_states: list[dict[str, str]] = []
    pending_bots: list[str] = []
    unproven_bots: list[str] = []
    for bot in classified:
        bot_findings = [f for f in findings if f.get('bot_kind') == bot]
        state = classify_bot(
            bot,
            proven,
            bool(bot_findings),
            in_progress,
            refused,
            stale,
            not_triggered,
            declined,
            causes_in,
            unrecognised,
            set(finished_review_bots or []),
        )
        bot_states.append({'bot_kind': bot, 'state': state})
        if state in _UNPROVEN_STATES:
            unproven_bots.append(bot)
            continue
        if any(f.get('resolution') == 'pending' for f in bot_findings):
            pending_bots.append(bot)

    # The quorum is over the REQUIRED set only — an optional bot appears in the
    # reported lists for visibility but never gates the mark-done, because its
    # silence is not a failure.
    required_unproven = [b for b in unproven_bots if b in required_set]
    required_pending = [b for b in pending_bots if b in required_set]

    # Triage-state-aware verdict. Before triage runs (``triage_ran`` False, the
    # FIND-only step) a pending finding is the expected awaiting-triage state and
    # must NOT block — only unproven REQUIRED bots gate the mark-done on the BOT axis.
    # After triage runs, a still-pending required finding is a real incompleteness.
    # The foreign axis is added below and is independent of both.
    if triage_ran:
        participation_complete = not required_pending and not required_unproven
    else:
        participation_complete = not required_unproven

    # A close-and-reopen re-binds the run's PR number, so every finding filed for the
    # replaced PR becomes foreign in one step and the ordinary respond pass skips it by
    # design. A disposed answer that never reached its provider is NOT handled, and a
    # verdict of "handled" over it is the report the incident produced: a non-zero count
    # beside a step that blocked nothing. A non-empty unanswered set therefore holds the
    # verdict, whatever the bot states were, so it cannot be read as handled.
    foreign_unanswered = list(read.get('foreign_unanswered_rows') or [])
    if foreign_unanswered:
        participation_complete = False

    # The CAUSE axis, reported only for bots this pass actually classified as refused:
    # {bot_kind, cause, cap} per refusing bot whose cause the caller supplied. It names
    # the remedy alongside the member — split for a structural ceiling, backoff for a
    # quota — and carries the ``cap`` the refusing notice stated so a recorded coverage
    # gap can be reconciled against the diff that was actually refused.
    #
    # ``cause`` is advisory for every value EXCEPT ``size``, which is state-determining
    # (:func:`_refusal_state`). It remains reported here either way: the overlay is what
    # a consumer reads to name the remedy, and dropping the row for the one cause that
    # also moves the state would hide the cap exactly where it is most needed.
    #
    # ``cap`` is ``''`` when the notice stated no figure — reported as UNKNOWN by the
    # emitter, never defaulted. A cap nobody observed would make the gap look audited
    # against a number that was invented here.
    #
    # Derive the refusal population per-record from the classifier rather than matching
    # against a second hand-maintained state set: a bot is refused exactly when its
    # classified state is the one ``_refusal_state`` maps its (class, cause) pair to —
    # the sole path to a refusal state (see ``classify_bot``). Any refusal member
    # ``_refusal_state`` can emit is therefore covered automatically, so a new member
    # cannot silently fall out of this overlay; a non-refused bot's state (participated
    # / declined / absent / …) never equals a refusal state and is excluded.
    refusal_causes_out = [
        {
            'bot_kind': rec['bot_kind'],
            'cause': causes_in[rec['bot_kind']],
            'cap': caps_in.get(rec['bot_kind'], ''),
        }
        for rec in bot_states
        if rec['bot_kind'] in causes_in
        and rec['state']
        == _refusal_state(
            bot_registry.rate_limit_class(rec['bot_kind']),
            causes_in[rec['bot_kind']],
            rec['bot_kind'] in unrecognised,
        )
    ]
    return {
        'status': 'success',
        'participation_complete': participation_complete,
        # Machine-readable restatement of the ceiling, so a consumer cannot read
        # this envelope as a statement about review quality without ignoring a
        # field that says otherwise in as many words.
        'proves': 'participation_only',
        'pending_bots': pending_bots,
        'unproven_bots': unproven_bots,
        'bot_states': bot_states,
        # The reviewer-state distribution as a compact one-line summary (D3), so a
        # ``display_detail`` reader can tell reviewed-and-clean from nobody-reviewed.
        # ``''`` for an empty roster — nothing to distribute.
        'review_state_summary': compose_review_state_summary(bot_states),
        # How big the refused diff actually was. Reported ALONGSIDE the caps rather
        # than per-bot: it is a property of the PR, identical for every reviewer that
        # refused it, so a per-bot column would repeat one measurement N times and
        # invite a reader to think each was measured separately. Empty when no size
        # refusal occurred or the diff could not be measured — UNKNOWN, never zero.
        'measured_diff_size': measured_diff_size,
        # The CAUSE axis per refusing bot with the ceiling its notice stated. Names the
        # remedy; state-determining for ``size``, advisory for every other value.
        'refusal_causes': refusal_causes_out,
        # What the guard DOES with this verdict. ``loop_back`` is the ordinary default;
        # ``escalate_ask`` with ``reason: refused_structural`` is the structural
        # exception, decided from the states just classified so a reader of the document
        # never has to re-derive it — and so the decision is identical whichever surface
        # observed the refusal. See :func:`guard_disposition`.
        'guard_action': guard_disposition(
            bot_states,
            required_bots,
            refusal_causes_out,
            measured_diff_size,
        ),
        # ADR-019 coverage discriminator for the membership test ``classify_bot``
        # applies: the POPULATION every configured token was checked against. Carried
        # unconditionally here so an ``unregistered_kind`` verdict is never a bare
        # name-rejection a reader cannot audit — "this name matches no reviewer we
        # know" is actionable only beside the set of names we DO know, which is also
        # the set the operator must pick the corrected token from. The emitter gates
        # the RENDERING on whether any token actually failed; the datum is always
        # present in the payload, so a programmatic consumer never has to re-derive it.
        'known_bot_kinds': bot_registry.bot_kinds(),
        # Which PR this read was about, and what could not be placed. A scoped read
        # and an unscoped one answer the same question with different evidence, so the
        # scope travels with the verdict instead of being inferred from the caller.
        'store_scope': read.get('store_scope', 'unscoped'),
        'foreign_stored_findings': read.get('foreign_stored_findings', 0),
        'foreign_stored_finding_ids': list(read.get('foreign_stored_finding_ids') or []),
        'foreign_unanswered_findings': len(foreign_unanswered),
        'foreign_unanswered_finding_ids': [row['hash_id'] for row in foreign_unanswered],
        'foreign_unanswered_finding_rows': [
            {'hash_id': row['hash_id'], 'pr_number': row['pr_number']} for row in foreign_unanswered
        ],
        'unscoped_stored_findings': read.get('unscoped_stored_findings', 0),
        'unscoped_stored_finding_ids': list(read.get('unscoped_stored_finding_ids') or []),
    }


def check_deficit(
    plan_id: str,
    required_bots: list[str],
    optional_bots: list[str] | None = None,
    participated_bots: dict[str, str] | None = None,
    in_progress_bots: list[str] | None = None,
    refused_bots: list[str] | None = None,
    stale_participation_bots: list[str] | None = None,
    declined_bots: list[str] | None = None,
    not_triggered: bool = False,
    refused_causes: dict[str, str] | None = None,
    refusal_size_caps: dict[str, str] | None = None,
    min_deficit: int = 1,
    unrecognised_refusal_bots: list[str] | None = None,
    finished_review_bots: list[str] | None = None,
) -> dict:
    """Classify each bot, count its FILED findings, and assess the deficit signal (D2).

    Reads the plan's ``pr-comment`` findings store to derive, per classified bot, its
    filed finding count and its reviewed-at-all predicate (the classification state
    is in :data:`_REVIEWED_STATES`), then hands the per-reviewer population to
    :func:`assess_deficit`. Takes the SAME observation inputs as
    :func:`check_completeness`, so the automatic-review step forwards the sets it has
    already gathered — ``refused_causes`` INCLUDED. The cause changes no verdict here
    (no refusal member is a :data:`_REVIEWED_STATES` member, so the assessment is
    identical either way), but the returned ``reviewers[]`` publishes a ``state``
    column, and that column must name the same member ``check`` would. Two commands
    reporting different states for one bot's refusal would be a disagreement no reader
    of the output could adjudicate.

    On an unreadable or unreached findings store returns the same error branches
    :func:`check_completeness` does — ``load_failure`` and
    ``findings_store_unresolved`` respectively — so a read that could not be
    performed is an UNKNOWN verdict rather than a false clean, and the two commands
    cannot name different faults for one store.
    """
    read = _read_pr_comment_findings(plan_id)
    if read['status'] != 'success':
        return read
    findings = read['findings']

    proven = dict(participated_bots or {})
    in_progress = set(in_progress_bots or [])
    refused = set(refused_bots or [])
    stale = set(stale_participation_bots or [])
    declined = set(declined_bots or [])
    # Consumed here for the SAME reason the cause is: it OVERRIDES which refusal member
    # a bot resolves to, and this command publishes a per-reviewer ``state`` column.
    # Omitting it would make ``deficit`` name a different member than ``check`` for one
    # refusal — the cross-command disagreement this module forbids in as many words.
    unrecognised = set(unrecognised_refusal_bots or [])
    required_set = set(required_bots)
    classified = list(required_bots) + [b for b in (optional_bots or []) if b not in required_set]

    # The SAME recovery ``check`` applies. It moves which member a bot resolves to, so
    # skipping it here would make the two commands report different states for one
    # refusal — the disagreement the docstring above forbids.
    causes_in = recover_causes_from_caps(refused_causes, refusal_size_caps)

    # The findings read here is NOT PR-scoped, deliberately. This signal measures a
    # reviewer's YIELD across the plan's whole record — how much a required reviewer
    # produced against a baseline — so narrowing it to one pull request would compare a
    # reviewer's output against a baseline drawn from a different population. The
    # consequence is stated rather than hidden: on a plan that spans several PRs, a bot
    # can read ``participated`` here (an earlier PR filed findings) and
    # ``participated_but_empty`` from a PR-scoped ``check``. The two verdicts answer
    # different questions — yield over the plan vs participation in one PR — and the
    # scoped one is the one that gates a merge.

    reviewers: list[dict] = []
    for bot in classified:
        bot_findings = [f for f in findings if f.get('bot_kind') == bot]
        state = classify_bot(
            bot,
            proven,
            bool(bot_findings),
            in_progress,
            refused,
            stale,
            not_triggered,
            declined,
            causes_in,
            unrecognised,
            set(finished_review_bots or []),
        )
        reviewers.append(
            {
                'bot_kind': bot,
                'reviewed': state in _REVIEWED_STATES,
                'finding_count': len(bot_findings),
                'state': state,
            }
        )

    result = assess_deficit(reviewers, required_bots, min_deficit=min_deficit)
    # Publish the per-reviewer population the verdict was computed over, so no figure
    # is a rate whose denominator is invisible — the defect this deliverable is about.
    result['reviewers'] = reviewers
    return result


def _emit_error_toon(payload: dict) -> None:
    """Print the error TOON block shared by the ``check`` and ``deficit`` emitters.

    The two commands share one findings read, so they must not render one store's
    refusal differently. One emitter is what makes that structural — two copies
    could only promise it.

    ``findings_store_state`` rides along on the store-refusal branch, where the
    payload carries it. It names WHICH unreached state produced the refusal
    (plan_absent vs unknown), which is the difference between "this plan lives in
    another checkout" and "no runtime-state root was resolved at all" — two
    different remedies that the error code alone does not separate.
    """
    emitted: dict[str, object] = {
        'status': payload.get('status', 'success'),
        'error': payload.get('error', 'unknown'),
    }
    if 'detail' in payload:
        emitted['detail'] = payload['detail']
    if 'findings_store_state' in payload:
        emitted['findings_store_state'] = payload['findings_store_state']
    print(serialize_toon(emitted))


def _emit_toon(payload: dict) -> None:
    """Print the documented TOON block through the canonical serializer.

    Every row set is narrowed to its declared columns before serialization, so the
    emitted table header stays the contract's rather than whatever keys the payload
    record happens to carry.
    """
    status = payload.get('status', 'success')
    if status == 'error':
        _emit_error_toon(payload)
        return

    emitted: dict[str, object] = {'status': status}
    emitted['participation_complete'] = bool(payload['participation_complete'])
    emitted['proves'] = payload['proves']
    summary = payload.get('review_state_summary', '')
    if summary:
        emitted['review_state_summary'] = summary
    pending = payload['pending_bots']
    if pending:
        emitted['pending_bots'] = list(pending)
    unproven = payload['unproven_bots']
    if unproven:
        emitted['unproven_bots'] = list(unproven)
    states = payload['bot_states']
    if states:
        emitted['bot_states'] = [{'bot_kind': record['bot_kind'], 'state': record['state']} for record in states]
    # The ADR-019 coverage discriminator for the registry-membership test, emitted
    # ONLY when at least one configured token actually failed it. The condition is
    # DERIVED from the states just rendered rather than from a second flag, so the
    # line cannot disagree with the verdict it qualifies.
    #
    # Gated rather than unconditional because the two cases need opposite things. When
    # a token failed, the kind set is the remedy — it names what the token should have
    # been, and without it the operator is told a name is wrong and not what is right.
    # When none failed, the same list is noise on every run: a population nobody is
    # being asked to choose from, printed beside a verdict it did not shape.
    if any(record['state'] == STATE_UNREGISTERED_KIND for record in states):
        emitted['known_bot_kinds'] = list(payload.get('known_bot_kinds') or [])
    # Emitted immediately before the causes it qualifies, and only when a refusal cause
    # was reported: a measured diff size standing alone would be a statistic about the
    # PR with nothing to reconcile it against.
    measured = payload.get('measured_diff_size', '')
    causes = payload.get('refusal_causes') or []
    if causes and measured:
        emitted['measured_diff_size'] = measured
    if causes:
        emitted['refusal_causes'] = [
            {
                'bot_kind': record['bot_kind'],
                'cause': record['cause'],
                # An unstated cap renders as the literal ``unknown``, never as an empty
                # column and never as a number: the reader must be able to tell "the
                # notice named no ceiling" from "the ceiling is N", because only the
                # second can be reconciled against a measured diff size.
                'cap': record.get('cap') or 'unknown',
            }
            for record in causes
        ]

    # What the guard does with the verdict. ``loop_back`` is emitted as the action
    # alone: the guard's default needs no fields, and an envelope that carried a
    # structural reason beside a loop-back would invite a consumer to escalate on it.
    # The escalation record is rendered FLAT for the same reason the rest of this
    # envelope is — one field per fact, so no consumer has to walk a nested object to
    # find the option set it must present.
    guard = payload.get('guard_action') or {'action': GUARD_ACTION_LOOP_BACK}
    emitted['guard_action'] = guard.get('action', GUARD_ACTION_LOOP_BACK)
    if guard.get('action') == GUARD_ACTION_ESCALATE_ASK:
        emitted['guard_reason'] = guard.get('reason', '')
        emitted['guard_bot_kind'] = guard.get('bot_kind', '')
        emitted['guard_refusal_cause'] = guard.get('refusal_cause', '')
        emitted['guard_refusal_class'] = guard.get('refusal_class', '')
        emitted['guard_cap'] = guard.get('cap') or 'unknown'
        emitted['guard_refused_diff_size'] = guard.get('measured_diff_size') or 'unknown'
        emitted['guard_unproven_bots'] = list(guard.get('unproven_bots') or [])
        emitted['guard_prompt_options'] = list(guard.get('prompt_options') or [])

    # The store scope travels with every verdict: a read scoped to one PR and a read of
    # the whole plan-scoped store answer the same question on different evidence, and a
    # consumer must be able to tell which one it holds.
    emitted['store_scope'] = payload.get('store_scope', 'unscoped')
    unscoped = list(payload.get('unscoped_stored_finding_ids') or [])
    if unscoped:
        # Rendered only when a row could not be placed: on a single-PR plan there is
        # nothing to place, and a permanent ``0`` beside a clean verdict is noise.
        emitted['unscoped_stored_findings'] = len(unscoped)
        emitted['unscoped_stored_finding_ids'] = unscoped
    # The provenance disclosure, emitted only when the store holds rows filed for
    # OTHER pull requests. ``pre_merge_gate`` reads this SERIALIZED response through
    # the executor, so a count held only in the in-process dict would arrive as zero
    # there and the merge record could never show it.
    #
    # The set is NAMED, not only counted. A close-and-reopen re-binds the run's PR, so
    # the replaced PR's findings all become foreign at once; a count alone let a step
    # report "5" and still read as handled while five disposed answers reached nobody.
    # The ids are what a later pass answers the rows by, so they travel beside the count.
    foreign = int(payload.get('foreign_stored_findings') or 0)
    if foreign:
        emitted['foreign_stored_findings'] = foreign
        ids = list(payload.get('foreign_stored_finding_ids') or [])
        if ids:
            emitted['foreign_stored_finding_ids'] = ids
    # The unanswered subset is the part that HOLDS the verdict — it is emitted on its own
    # so the reader can tell "rows exist, all answered" from "rows exist, answers lost".
    unanswered_rows = list(payload.get('foreign_unanswered_finding_rows') or [])
    if unanswered_rows:
        emitted['foreign_unanswered_findings'] = len(unanswered_rows)
        emitted['foreign_unanswered_finding_ids'] = [row['hash_id'] for row in unanswered_rows]
        emitted['foreign_unanswered_finding_rows'] = [
            {'hash_id': row['hash_id'], 'pr_number': row['pr_number']} for row in unanswered_rows
        ]

    print(serialize_toon(emitted))


def declared_size_caps() -> list[dict]:
    """Report, per REGISTERED bot, whether it declares a diff-SIZE ceiling (D1).

    The ADVANCE-disclosure surface. Every other verdict in this module is computed
    from an observed refusal, which means the structural gap is only ever discovered
    after a reviewer has already declined — at the merge gate, where the remaining
    options are expensive. A size ceiling is different in kind: it is a declared
    property of the REVIEWER, not an outcome of the run, and a diff's size is
    measurable at PR creation. So the exclusion is knowable in advance, and a plan
    whose footprint will exceed a ceiling can consult this before requesting a review
    rather than reading an unexplained non-participation afterwards.

    ⭐ The exclusion also recurs BY SIZE rather than by chance: the ceiling is fixed,
    so every plan over it gets no review from that reviewer, predictably and forever.
    That is exactly the kind of gap worth disclosing once rather than rediscovering
    per plan.

    Each record carries:

    - ``bot_kind`` — the registered reviewer.
    - ``structural_cap`` — whether it declares a size-caused refusal at all, DERIVED
      from ``refusal_size_patterns`` so the disclosure cannot disagree with the
      classification (one declaration, two readers).
    - ``cap_extractable`` — whether the bot also declares a pattern that reads the cap
      VALUE out of its notice. It is reported separately, and honestly, because the
      two are independent: a reviewer can have a ceiling nobody has taught the
      registry to read. Collapsing them would let "declares a ceiling" be misread as
      "the ceiling's value is recoverable", which is the sort of overstatement the
      unknown-cap handling elsewhere in this module exists to avoid.

    The population is the registry's, in its deterministic order — never a literal
    list here, so a reviewer added or reclassified in a standards doc is disclosed
    automatically.
    """
    return [
        {
            'bot_kind': bot,
            'structural_cap': bot_registry.has_structural_size_cap(bot),
            'cap_extractable': bool(bot_registry.refusal_size_cap_patterns(bot)),
        }
        for bot in bot_registry.bot_kinds()
    ]


def _emit_size_caps_toon(payload: dict) -> None:
    """Print the advance-disclosure TOON block for the ``size-caps`` subcommand."""
    emitted: dict[str, object] = {'status': payload.get('status', 'success')}
    rows = payload.get('size_capped_reviewers') or []
    if rows:
        emitted['size_capped_reviewers'] = [
            {
                'bot_kind': record['bot_kind'],
                'structural_cap': bool(record['structural_cap']),
                'cap_extractable': bool(record['cap_extractable']),
            }
            for record in rows
        ]
    print(serialize_toon(emitted))


#: The step whose params carry the configured review-bot roster. Spelled once and
#: read by both the manuscript sites (``automatic-review`` and the pre-merge
#: barrier) through :func:`read_roster`, so neither can drift to a different step.
ROSTER_STEP_ID = 'plan-marshall:automatic-review'
#: The manifest phase the roster snapshot lives under.
ROSTER_PHASE = '6-finalize'
_MANIFEST_NOTATION = 'plan-marshall:manage-execution-manifest:manage-execution-manifest'


def _run_manifest_step_params(plan_id: str) -> dict:
    """Read the roster's step-params snapshot through the executor.

    The single executor seam this module's ONE cross-skill read goes through. A
    call that could not run, produced no output, or was not parseable comes back as
    an error payload carrying the manifest's own message, never as an empty params
    object — an unreadable configuration and an empty one are different answers.
    """
    import subprocess

    from file_ops import get_executor_path

    argv = [
        'step-params',
        'get',
        '--plan-id',
        plan_id,
        '--phase',
        ROSTER_PHASE,
        '--step-id',
        ROSTER_STEP_ID,
    ]
    try:
        completed = subprocess.run(
            [sys.executable, str(get_executor_path()), _MANIFEST_NOTATION, *argv],
            capture_output=True,
            text=True,
            check=False,
            timeout=300,
        )
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        return {'status': 'error', 'error': 'roster_unreadable', 'detail': f'{_MANIFEST_NOTATION} could not run: {exc}'}
    return _manifest_result(completed)


def _manifest_result(completed) -> dict:
    """Turn one finished manifest call into a parsed payload or a failed read.

    ⛔ **A non-zero exit is a failed read even when its stdout parses.** The manifest
    verb can emit a payload and still exit non-zero, and a roster parsed out of that
    payload would change the required-reviewer quorum on a call that reported failure.
    The exit code is therefore checked BEFORE any parsing, and the three failure shapes
    (non-zero exit, no output, unparseable output) all answer the same
    ``roster_unreadable`` error.
    """
    from toon_parser import parse_toon

    if completed.returncode != 0:
        return {
            'status': 'error',
            'error': 'roster_unreadable',
            'detail': (
                f'{_MANIFEST_NOTATION} exited with code {completed.returncode}: '
                f'{completed.stderr.strip() or "no stderr"}'
            ),
        }
    stdout = completed.stdout or ''
    if not stdout.strip():
        return {
            'status': 'error',
            'error': 'roster_unreadable',
            'detail': f'{_MANIFEST_NOTATION} step-params get produced no output (exit_code=0)',
        }
    try:
        return parse_toon(stdout)
    except Exception as exc:
        return {
            'status': 'error',
            'error': 'roster_unreadable',
            'detail': f'step-params output not parseable as TOON: {exc}',
        }


def _roster_value(value: object) -> str | None:
    """Normalise a roster param value to the comma-separated form ``_split_bots`` reads.

    The composed snapshot carries a comma-separated string, but a per-plan override may
    carry a real list. Both are LEGITIMATE roster shapes, so the list is joined rather
    than rejected; the token SHAPE check (a pair token on a bare-form flag) then runs
    uniformly over either form. A value of any other type is stringified so
    :func:`_split_bots` still sees a string — the read is then a wrong roster rather
    than a traceback, and an empty result reports as an empty roster only because the
    caller reached the success arm.
    """
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        return ','.join(str(item) for item in value)
    return str(value)


def read_roster(plan_id: str, *, runner=None) -> dict:
    """Read the configured review-bot roster, distinguishing unreadable from empty.

    ``runner`` is the step-params reader, injectable so the contract can be tested
    without a plan directory; it defaults to :func:`_run_manifest_step_params`.

    Returns ``status: success`` with ``roster_read: true``, ``required_bots`` and
    ``optional_bots`` when the snapshot was READ — including when the read roster
    configures nobody, which is a real, decided, empty quorum. Returns
    ``status: error`` with ``roster_read: false``, ``error: roster_unreadable`` and a
    ``reason`` naming the input that could not be read when it was NOT read, and
    carries NO bot list at all: an absent list and an empty list must never be
    confusable, because collapsing them is exactly how a bot nobody configured
    becomes a bot nobody required. The caller treats the error as a hard stop.
    """
    reader = runner or _run_manifest_step_params
    result = reader(plan_id)
    if result.get('status') != 'success':
        return {
            'status': 'error',
            'error': 'roster_unreadable',
            # The manifest's own error code, carried STRUCTURED. A caller that
            # must distinguish "this plan has no such step" from "the read
            # failed" cannot do it from the human-readable reason: a parse error
            # quotes the rejected token, which could itself contain that word.
            'error_code': str(result.get('error') or ''),
            'roster_read': False,
            'reason': (
                'the configured review-bot roster could not be read from the '
                f'{ROSTER_STEP_ID} step params ({result.get("error") or "unknown"}'
                + (f': {result.get("detail")}' if result.get('detail') else '')
                + ')'
            ),
        }
    params = result.get('params')
    if not isinstance(params, dict):
        return {
            'status': 'error',
            'error': 'roster_unreadable',
            'roster_read': False,
            'reason': f'the {ROSTER_STEP_ID} step carried no param object',
        }
    try:
        required = _split_bots(_roster_value(params.get('required_bots')), '--required-bots')
        optional = _split_bots(_roster_value(params.get('optional_bots')), '--optional-bots')
    except (MalformedBotFlag, AttributeError, TypeError) as exc:
        # A roster that could not be PARSED is as unreadable as one that could not be
        # fetched: the caller must stop rather than receive a partly-read roster.
        return {
            'status': 'error',
            'error': 'roster_unreadable',
            'roster_read': False,
            'reason': f'the {ROSTER_STEP_ID} roster could not be parsed: {exc}',
        }
    return {
        'status': 'success',
        'roster_read': True,
        'required_bots': required,
        'optional_bots': optional,
    }


def _emit_roster_toon(payload: dict) -> None:
    """Print the roster read, keeping an unreadable roster distinct from an empty one."""
    emitted: dict[str, object] = {'status': payload.get('status', 'success')}
    if emitted['status'] == 'error':
        emitted['error'] = payload.get('error', 'roster_unreadable')
        # Forwarded verbatim (empty when the manifest answered no code): the
        # caller's only structural discriminator between an absent step and a
        # failed read.
        emitted['error_code'] = payload.get('error_code', '')
        emitted['roster_read'] = bool(payload.get('roster_read', False))
        emitted['reason'] = payload.get('reason', '')
        print(serialize_toon(emitted))
        return
    emitted['roster_read'] = True
    # Emitted even when empty: the empty list IS the answer for a read roster, and
    # dropping it would make "configured nobody" indistinguishable from "not read".
    emitted['required_bots'] = list(payload.get('required_bots') or [])
    emitted['optional_bots'] = list(payload.get('optional_bots') or [])
    print(serialize_toon(emitted))


def cmd_roster(args: argparse.Namespace) -> int:
    """Read the configured review-bot roster and emit it, failing closed on a bad read."""
    payload = read_roster(args.plan_id)
    _emit_roster_toon(payload)
    return 0 if payload.get('status') == 'success' else 1


def cmd_size_caps(args: argparse.Namespace) -> int:
    """Emit the per-reviewer structural-size-ceiling disclosure.

    Takes no plan and reads no PR: the answer is registry data, which is what makes it
    consultable before a plan has a PR at all.
    """
    del args  # the disclosure is registry-wide; there is nothing to scope it by
    _emit_size_caps_toon({'status': 'success', 'size_capped_reviewers': declared_size_caps()})
    return 0


def _emit_deficit_toon(payload: dict) -> None:
    """Print the deficit-signal TOON block.

    The ``gates_merge: false`` line is emitted verbatim so a reader — or a cold read
    of the rendered output — sees in as many words that this signal moves no gate.
    """
    status = payload.get('status', 'success')
    if status == 'error':
        _emit_error_toon(payload)
        return

    emitted: dict[str, object] = {'status': status}
    emitted['verdict'] = payload['verdict']
    emitted['proves'] = payload['proves']
    emitted['gates_merge'] = bool(payload['gates_merge'])
    emitted['baseline_max'] = payload['baseline_max']
    baseline = payload['baseline_reviewers']
    if baseline:
        emitted['baseline_reviewers'] = list(baseline)
    required_reviewed = payload['required_reviewed']
    if required_reviewed:
        emitted['required_reviewed'] = list(required_reviewed)
    deficits = payload['deficit_reviewers']
    if deficits:
        emitted['deficit_reviewers'] = [
            {
                'bot_kind': record['bot_kind'],
                'findings': record['findings'],
                'deficit': record['deficit'],
            }
            for record in deficits
        ]
    reviewers = payload.get('reviewers') or []
    if reviewers:
        emitted['reviewers'] = [
            {
                'bot_kind': record['bot_kind'],
                'reviewed': bool(record['reviewed']),
                'finding_count': record['finding_count'],
                'state': record['state'],
            }
            for record in reviewers
        ]

    print(serialize_toon(emitted))


def _split_bots(raw: str | None, flag: str = 'a bare-form bot flag') -> list[str]:
    """Split a bare-form ``bot_kind`` list into its non-empty members.

    Absent, empty, and whitespace-only values all read as the empty list, so the
    bare-flag, omitted-flag, and explicitly-empty forms agree without a caller-side
    emptiness check.

    A ``bot_kind:evidence_kind`` PAIR token is a SHAPE violation for a bare-form flag
    and is REJECTED with :class:`MalformedBotFlag`. Fed a pair, a bare-form flag would
    read it as a bot literally named ``bot_kind:evidence_kind``, which matches no
    configured bot and vanishes silently while the real bot resolves to ``absent`` —
    the same polarity-selecting misparse the pair-form flags reject in the other
    direction. Rejecting it keeps the flag SET internally consistent: a token
    forwarded to the wrong flag form fails loudly instead of being reinterpreted into
    a blocking verdict nobody computed.
    """
    bots: list[str] = []
    for entry in (raw or '').split(','):
        entry = entry.strip()
        if not entry:
            continue
        if ':' in entry:
            raise MalformedBotFlag(
                f'{flag} expects bare bot_kind tokens but received the pair-shaped '
                f'token {entry!r}. A bot_kind:value pair belongs on one of the '
                f'pair-form flags; fed to a bare-form flag it would be read as a bot '
                f'named {entry!r} and silently match nothing. The pair-form set is '
                f'named generically here on purpose — an earlier message listed two '
                f'flags by name and went stale when the set grew to four; the module '
                f'docstring states the current partition, and _parse_bot_observations '
                f'is what defines it.'
            )
        bots.append(entry)
    return bots


def _parse_bot_observations(args: argparse.Namespace) -> dict:
    """Parse the shared bot-observation flags into the classifier's input sets.

    Both the ``check`` and ``deficit`` subcommands classify each bot from the same
    observation flags, so the parse-by-FORM logic lives here once. The routing below
    IS the form partition the module docstring states — four pair-form flags across
    THREE parses, and every remaining flag bare-form through :func:`_split_bots`:

    - ``--participated-bots`` — ``{bot_kind, evidence_kind}`` pairs from the producer
      verbatim, through :func:`parse_participation` (which also applies the
      participation admissibility filter);
    - ``--stale-participation-bots`` — the SAME evidence-typed pair shape, but through
      :func:`parse_stale_participation`, which deliberately does NOT re-apply that
      filter (see that function for why re-applying it downgraded
      ``participated_stale`` to ``absent``);
    - ``--refused-causes`` and ``--refusal-size-caps`` — ``{bot_kind, value}`` pairs
      through :func:`parse_causes`, which checks the SHAPE only.

    Raises :class:`MalformedBotFlag` when a token's shape does not match its flag's
    form; each command renders that as a structured ``status: error`` UNKNOWN verdict
    with a NON-ZERO exit and no verdict field, never a false pass and never a false
    block.
    """
    return {
        'required_bots': _split_bots(args.required_bots, '--required-bots'),
        'optional_bots': _split_bots(args.optional_bots, '--optional-bots'),
        'participated_bots': parse_participation(args.participated_bots, '--participated-bots'),
        'in_progress_bots': _split_bots(args.in_progress_bots, '--in-progress-bots'),
        'refused_bots': _split_bots(args.refused_bots, '--refused-bots'),
        # --stale-participation-bots is EVIDENCE-TYPED like --participated-bots: it is
        # fed the producer's stale_participation_bots[] pair records verbatim, so it
        # takes the same pair form and the classifier reads only the bot_kinds. It has
        # its OWN parse rather than reusing parse_participation, because that one also
        # applies the participation ADMISSIBILITY filter — a question the producer
        # already answered for these pairs, and one that can only subtract here. When
        # it did subtract, the observation vanished and the bot resolved to `absent`
        # (escalate) instead of `participated_stale` (re-trigger). See
        # parse_stale_participation for the full rationale and the rejected
        # raise-instead alternative.
        'stale_participation_bots': list(
            parse_stale_participation(args.stale_participation_bots, '--stale-participation-bots')
        ),
        'declined_bots': _split_bots(args.declined_bots, '--declined-bots'),
        # Bare-form: the producer emits {bot_kind, evidence_kind} records, and the done
        # rule needs only the bot_kind. It is NOT interchangeable with the stale set:
        # the stale set also carries marker-bearing comments that are not finished
        # reviews, and done must never rest on one of those.
        'finished_review_bots': _split_bots(args.finished_review_bots, '--finished-review-bots'),
        # Shared by BOTH subcommands: the cause is state-determining for ``size``, and
        # ``deficit`` publishes a per-reviewer ``state`` column, so parsing it here is
        # what keeps the two commands from naming different members for one refusal.
        'refused_causes': parse_causes(args.refused_causes, '--refused-causes'),
        # Shared with ``check`` for the same reason the cause is: the cap drives the
        # fail-closed cause recovery, which decides a member.
        'refusal_size_caps': parse_causes(args.refusal_size_caps, '--refusal-size-caps'),
        # Bare-form: the producer emits {bot_kind, layer, excerpt, ...} records, and the
        # classifier needs only the bot_kind — the layer and excerpt are the operator's
        # remedy, not an input to the member. Shared by both commands because it
        # OVERRIDES the member, exactly as the cause does.
        'unrecognised_refusal_bots': _split_bots(args.unrecognised_refusal_bots, '--unrecognised-refusal-bots'),
    }


def cmd_check(args: argparse.Namespace) -> int:
    """Run the completeness predicate and emit the summary TOON to stdout.

    The bot-list flags are parsed by FORM (see :func:`_parse_bot_observations`)
    before the predicate runs. A token whose shape does not match its flag's form is
    a :class:`MalformedBotFlag` caller error, rendered as a structured ``status:
    error`` with a NON-ZERO exit and NO ``participation_complete`` field, so the
    caller reads it as an UNKNOWN verdict (never a false pass and never a false
    block) — the same shape the load-failure branch and the doc's UNKNOWN-verdict
    handling already expect.
    """
    try:
        obs = _parse_bot_observations(args)
    except MalformedBotFlag as exc:
        _emit_toon({'status': 'error', 'error': 'malformed_bot_flag', 'detail': str(exc)})
        return 1
    payload = check_completeness(
        args.plan_id,
        obs['required_bots'],
        optional_bots=obs['optional_bots'],
        triage_ran=args.triage_ran,
        participated_bots=obs['participated_bots'],
        in_progress_bots=obs['in_progress_bots'],
        refused_bots=obs['refused_bots'],
        stale_participation_bots=obs['stale_participation_bots'],
        declined_bots=obs['declined_bots'],
        finished_review_bots=obs['finished_review_bots'],
        not_triggered=args.not_triggered,
        refused_causes=obs['refused_causes'],
        refusal_size_caps=obs['refusal_size_caps'],
        measured_diff_size=args.measured_diff_size,
        unrecognised_refusal_bots=obs['unrecognised_refusal_bots'],
        pr_number=args.pr_number,
    )
    _emit_toon(payload)
    return 0 if payload.get('status') == 'success' else 1


def cmd_deficit(args: argparse.Namespace) -> int:
    """Run the deficit signal and emit its TOON to stdout.

    A REVIEWER-QUALITY observation, never a merge verdict — the emitted envelope
    carries ``gates_merge: false``. Shares the observation-flag parsing with
    ``check``; a :class:`MalformedBotFlag` is an UNKNOWN verdict exactly as there.
    """
    try:
        obs = _parse_bot_observations(args)
    except MalformedBotFlag as exc:
        _emit_deficit_toon({'status': 'error', 'error': 'malformed_bot_flag', 'detail': str(exc)})
        return 1
    payload = check_deficit(
        args.plan_id,
        obs['required_bots'],
        optional_bots=obs['optional_bots'],
        participated_bots=obs['participated_bots'],
        in_progress_bots=obs['in_progress_bots'],
        refused_bots=obs['refused_bots'],
        stale_participation_bots=obs['stale_participation_bots'],
        declined_bots=obs['declined_bots'],
        finished_review_bots=obs['finished_review_bots'],
        not_triggered=args.not_triggered,
        refused_causes=obs['refused_causes'],
        refusal_size_caps=obs['refusal_size_caps'],
        min_deficit=args.min_deficit,
        unrecognised_refusal_bots=obs['unrecognised_refusal_bots'],
    )
    _emit_deficit_toon(payload)
    return 0 if payload.get('status') == 'success' else 1


def cmd_trigger_bot(args: argparse.Namespace) -> int:
    """List the bots trigger B must request a fresh review from.

    Production entry point for the automatic-review trigger-B workflow. The
    caller forwards what it observed and this command returns the list — the
    selection rule lives in :func:`list_bots_for_trigger` once, so the workflow
    never re-derives it:

    - ``--stale-participation-bots`` takes the producer's
      ``stale_participation_bots[]`` verbatim, in the same
      ``bot_kind:evidence_kind`` pair form the ``check`` flag of that name takes
      and through the same :func:`parse_stale_participation`.
    - ``--required-bots`` / ``--optional-bots`` take the configured lists.
    - ``--reviewed-commit-sha`` and ``--head-sha`` decide whether the bots with a
      stored finding are joined: they are when both are supplied and differ. An
      absent value on either side joins nothing, because a comparison that was
      not made says nothing about whether those findings are out of date.
    - ``--pr-number`` scopes that stored-finding population to the pull request being
      worked. This plan's findings store is plan-scoped, so without it a bot whose
      finding was filed for an EARLIER PR of the same plan is joined and triggered
      here although nothing about it is out of date for this PR. Unplaceable PENDING
      (legacy, no recorded PR) rows are reported in ``unscoped_stored_findings`` rather
      than joined when the store spans more than one PR; a settled legacy row is
      excluded too but is not reported — see :func:`_scope_findings`.

    The stored-finding bots are read from the plan's findings store here, not
    supplied by the caller. A store that cannot be read is the same structured
    error ``check`` returns — never an empty population, which would silently
    drop every stored-finding bot from the list.
    """
    try:
        stale = list(parse_stale_participation(args.stale_participation_bots, '--stale-participation-bots'))
        required = _split_bots(args.required_bots, '--required-bots')
        optional = _split_bots(args.optional_bots, '--optional-bots')
    except MalformedBotFlag as exc:
        print(serialize_toon({'status': 'error', 'error': 'malformed_bot_flag', 'detail': str(exc)}))
        return 1
    read = _read_pr_comment_findings(args.plan_id, args.pr_number)
    if read['status'] != 'success':
        print(serialize_toon(read))
        return 1
    stored = sorted({str(f.get('bot_kind') or '') for f in read['findings']} - {''})
    reviewed_sha = (args.reviewed_commit_sha or '').strip()
    head_sha = (args.head_sha or '').strip()
    payload = list_bots_for_trigger(
        stale,
        stored,
        required,
        optional_bots=optional,
        stored_findings_stale=bool(reviewed_sha and head_sha and reviewed_sha != head_sha),
        finished_review_bots=_split_bots(getattr(args, 'finished_review_bots', ''), '--finished-review-bots'),
    )
    # The scope travels with the list: a caller must be able to tell that the join it
    # got was scoped to its PR, and which rows nobody can place. The unscoped fields are
    # emitted only when there IS such a row — a permanent ``0`` beside a clean list is
    # noise, and the return shape documents them as conditional.
    payload['store_scope'] = read.get('store_scope', 'unscoped')
    unscoped_ids = list(read.get('unscoped_stored_finding_ids') or [])
    if unscoped_ids:
        payload['unscoped_stored_findings'] = len(unscoped_ids)
        payload['unscoped_stored_finding_ids'] = unscoped_ids
    print(serialize_toon(payload))
    return 0


def _add_bot_observation_flags(sub: argparse.ArgumentParser) -> None:
    """Add the observation flags shared by the ``check`` and ``deficit`` subcommands.

    ``--plan-id`` plus the list flags added below and the PR-wide ``--not-triggered`` bool —
    the classifier's whole input surface. Factored so the two subcommands cannot
    drift in flag name, ``nargs``, or ``const`` (a drift would silently change how an
    empty list parses on one command but not the other).
    """
    sub.add_argument('--plan-id', required=True)
    sub.add_argument(
        '--required-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated review-bot kinds whose participation is REQUIRED. For '
            'check these and only these form the completeness quorum; for deficit '
            'they are the reviewers whose YIELD is compared against the baseline. An '
            'empty list is a valid configured state. May be supplied bare (no value), '
            'which reads as the empty list.'
        ),
    )
    sub.add_argument(
        '--optional-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated review-bot kinds whose participation is OPTIONAL. '
            'Classified and reported for visibility but NEVER gating; for deficit they '
            'are candidate baseline reviewers. May be supplied bare (no value), which '
            'reads as the empty list.'
        ),
    )
    sub.add_argument(
        '--participated-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated EVIDENCE-TYPED participation pairs, each '
            'bot_kind:evidence_kind, as reported by github_pr fetch_findings. A '
            "pair is admitted only when evidence_kind is one of that bot's "
            'declared participation_evidence publish shapes; a bare bot_kind with '
            'no evidence_kind is rejected, because unqualified presence does not '
            'prove a bot reviewed this diff. This proves PARTICIPATION only, never '
            'review quality. May be supplied bare (no value), which reads as the '
            'empty list — zero proven participants, never a pass.'
        ),
    )
    sub.add_argument(
        '--in-progress-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated review-bot kinds whose review was still running '
            '(completion check not yet terminal) when the poll budget expired. '
            'A required bot here is classified in_progress and blocks. May be '
            'supplied bare (no value), which reads as the empty list.'
        ),
    )
    sub.add_argument(
        '--refused-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated review-bot kinds observed publishing a refusal '
            'notice. Supply only the observation — the member is assigned here, never '
            "by the caller: each bot's registry three-valued rate_limit_class gives "
            'the DEFAULT member (refused_awaitable / refused_hard / refused_unknown), '
            'and two per-refusal observations override it — a size cause (from '
            '--refused-causes) gives refused_structural, and an unreadable notice '
            '(from --unrecognised-refusal-bots) gives refused_unknown. May be '
            'supplied bare (no value), which reads as the empty list.'
        ),
    )
    sub.add_argument(
        '--stale-participation-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated bot_kind:evidence_kind pairs — the SAME evidence-typed '
            'form as --participated-bots, and the exact shape github_pr '
            "fetch_findings emits in stale_participation_bots[], so the producer's "
            'output forwards here verbatim. Each names a bot whose observed comment '
            'was already admissible evidence but failed the '
            'participation_requires_update currency test; the classifier reads only '
            'the bot_kind. A required bot here is classified participated_stale and '
            'blocks — it published against an earlier HEAD, so nothing has reviewed '
            'the current diff — but the remedy is a re-review trigger, not the '
            'non-participation escalation absent calls for. A bare bot_kind with no '
            'evidence_kind is rejected as malformed (a bare token belongs on a '
            'bare-form flag). May be supplied bare (no value), which reads as the '
            'empty list.'
        ),
    )
    sub.add_argument(
        '--declined-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated review-bot kinds that were asked to review the merge '
            'candidate (a re-review was triggered) and answered WITHOUT producing a '
            'review of it — an incremental-review decline (re-review matched: true '
            'with head_sha_verified: false). A required bot here is classified '
            'declined and blocks — it engaged but did not review this commit — but '
            'the remedy is to accept the decline, not to re-trigger a bot that '
            'already declined. Distinct from --refused-bots (an explicit rate-limit / '
            'quota / size notice) and --stale-participation-bots (a review that '
            'exists but predates the merge candidate). May be supplied bare (no '
            'value), which reads as the empty list.'
        ),
    )
    sub.add_argument(
        '--finished-review-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated review-bot kinds holding an admitted FINISHED review of '
            'SOME commit on this pull request, from github_pr fetch_findings '
            'finished_review_bots[] — a formal review record, or a summary whose '
            'coverage marker is readable, kind=reviewed and names a covered commit. '
            'This is the done rule input: a bot declaring review_complete_after_handling '
            'is complete on a stale report ONLY when it also appears here. Omitted or '
            'empty means no bot is done — the fail-closed direction, because a '
            'marker-bearing comment that is not a finished review must never satisfy a '
            'quorum. May be supplied bare (no value), which reads as the empty list.'
        ),
    )
    sub.add_argument(
        '--refused-causes',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated bot_kind:cause pairs — the exact shape github_pr '
            'fetch_findings emits in refused_causes[], forwarded verbatim. cause is '
            'the refusal CAUSE axis (size / quota), orthogonal to rate_limit_class: '
            'size means the diff is over a per-PR ceiling (remedy: split the diff, or '
            'accept the gap under a recorded merge authorization — never wait and never '
            'demote a required reviewer), quota means a rate/budget '
            'limit (remedy: backoff). A size cause resolves the bot to '
            'refused_structural whatever its rate_limit_class says, because a per-bot '
            'class cannot separate two causes one bot refuses under; every other cause '
            'is advisory and leaves the awaitability split untouched. Shared by check '
            'and deficit so both report the same state for one refusal. May be '
            'supplied bare (no value), which reads as the empty list.'
        ),
    )
    sub.add_argument(
        '--refusal-size-caps',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated bot_kind:cap pairs — the shape github_pr fetch_findings '
            'emits in refused_size_caps[], forwarded verbatim. cap is the diff-size '
            "ceiling the bot's OWN refusal notice stated, so a recorded coverage gap "
            'can be reconciled against the diff that was actually refused instead of '
            'being asserted. Sparse by design: a quota refusal states no ceiling and a '
            'size notice may state none, and an absent entry is reported as an UNKNOWN '
            'cap rather than defaulted. A cap arriving WITHOUT its cause recovers the '
            'cause fail-closed (a cap is only ever produced for a size refusal), which '
            'is why this flag is shared by check and deficit: were it on one command '
            'only, the two would name different members for that refusal. May be '
            'supplied bare (no value), which reads as the empty list.'
        ),
    )
    sub.add_argument(
        '--unrecognised-refusal-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated review-bot kinds whose refusal NO arm of the recognition '
            "stack could read — the bot_kinds from github_pr fetch_findings' "
            'unrecognised_refusal[] records. Supply the bot kinds only; the layer and '
            "excerpt on those records are the operator's remedy, not an input to the "
            'member. A bot here resolves to refused_unknown REGARDLESS of its declared '
            'rate_limit_class: an unparsed notice supports no claim about its own '
            'awaitability, so a bot declaring awaitable_window must not be offered a '
            'wait on a window nobody observed. This is the SECOND override of the '
            'class mapping (the first being a size cause -> refused_structural), and '
            'like that one it is shared by check and deficit so both name the same '
            'member for one refusal. May be supplied bare (no value), which reads as '
            'the empty list.'
        ),
    )
    sub.add_argument(
        '--not-triggered',
        action='store_true',
        default=False,
        help=(
            'PR-WIDE: pass when no pull_request-event workflow run exists for this '
            'PR, as reported by github_pr pull_request_runs / ci checks '
            'pull-request-runs. Every required bot then resolves not_triggered '
            'instead of absent — still blocking, but the remedy is to trigger the '
            'review rather than escalate a reviewer that was asked and stayed '
            'silent. A store_true bool, not a bot list: the condition holds for '
            'every bot at once. Omit it whenever a pull_request run exists, '
            'INCLUDING one that concluded skipped — a skipped run was still '
            'triggered.'
        ),
    )


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(
        description=(
            'Step-done PARTICIPATION predicate for automatic-review. Proves that '
            'every required bot published a review artifact against this diff — '
            'never that the diff was reviewed well.'
        ),
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(dest='command', required=True)

    check_parser = subparsers.add_parser(
        'check',
        help="Report whether every REQUIRED bot's participation is proven and triaged",
        allow_abbrev=False,
    )
    _add_bot_observation_flags(check_parser)
    check_parser.add_argument(
        '--triage-ran',
        action='store_true',
        default=False,
        help=(
            'Whether the dispatcher-owned unified triage has already run. Omit '
            '(the FIND-only default) so a pending finding does NOT block '
            'completeness — only unproven REQUIRED bots gate the mark-done. Pass '
            'it once triage has run so a still-pending required finding blocks as '
            'a real incompleteness.'
        ),
    )
    check_parser.add_argument(
        '--measured-diff-size',
        # ``nargs='?'`` + ``const=''`` for the SAME reason every list flag on
        # ``_add_bot_observation_flags`` carries it, and the reason is the caller's
        # transport rather than this flag's type. Both documented call sites (the FIND
        # step's participation guard and the pre-merge barrier) interpolate this flag
        # UNCONDITIONALLY into one command block — so on the COMMON path, where no size
        # refusal occurred and the producer measured nothing, the placeholder is empty.
        # Quoted, it arrives as ``--measured-diff-size ''``: the generated executor keeps
        # an empty string that is the value of the option before it. Unquoted, the shell
        # removes it and the call arrives as a BARE ``--measured-diff-size``. Without the
        # optional value the bare form is an argparse rejection (exit 2), which both call
        # sites route to their UNKNOWN verdict — the one verdict where the force-done
        # hatch is explicitly unavailable — so that form would deadlock the step. Both
        # forms read as ``''``, byte-identical to omitting the flag, so "unmeasured is
        # reported as unknown, never as zero" holds for each.
        nargs='?',
        const='',
        default='',
        help=(
            "How big the refused diff actually was, as github_pr fetch_findings' "
            'measured_diff_size field (e.g. "1240 changed lines"). Reported alongside '
            'the caps so an accepted coverage gap is AUDITABLE — a cap without the '
            'size that hit it is a claim the reader must take on trust. A single '
            'scalar, not a per-bot list: it is a property of the PR, identical for '
            'every reviewer that refused it. Its unit rides inside the value and is '
            "deliberately not the reviewer's unit, so the two figures are an "
            'order-of-magnitude comparison rather than an equality check. May be '
            'supplied bare (no value), which reads exactly as omitting it — unmeasured, '
            'reported as unknown, never as zero.'
        ),
    )
    check_parser.add_argument(
        '--pr-number',
        type=int,
        default=None,
        help=(
            'The pull request this verdict is about. Supplying it scopes the findings '
            "read to THAT PR's stored findings; the plan's findings store is plan-scoped, "
            'so an earlier PR of the same plan would otherwise join the current one. '
            'Omitted, every stored finding joins and the payload reports '
            'store_scope: unscoped. A PENDING legacy row (no recorded PR) is reported in '
            'unscoped_stored_findings rather than joined when the store spans more than '
            'one PR; a settled legacy row is excluded too but is not reported.'
        ),
    )
    check_parser.set_defaults(func=cmd_check)

    deficit_parser = subparsers.add_parser(
        'deficit',
        help=(
            'Report whether a REQUIRED reviewer under-produced against a real '
            'baseline — a reviewer-quality signal, never a merge verdict'
        ),
        allow_abbrev=False,
    )
    _add_bot_observation_flags(deficit_parser)
    deficit_parser.add_argument(
        '--min-deficit',
        type=int,
        default=1,
        help=(
            'The smallest baseline-minus-required finding-count gap that counts as a '
            'deficit (default 1). A required reviewer that reviewed the diff yet '
            'produced at least this many fewer findings than the best baseline '
            'reviewer is reported. The signal fires only when a baseline exists (some '
            'non-required reviewer reviewed the same diff) and never on 0 : 0 against '
            'a real baseline; with no baseline the verdict is unassessable, never a '
            'deficit. This gates no merge.'
        ),
    )
    deficit_parser.set_defaults(func=cmd_deficit)

    size_caps_parser = subparsers.add_parser(
        'size-caps',
        help=(
            'Report which registered reviewers declare a diff-SIZE ceiling — the '
            'ADVANCE-disclosure surface, answerable before any review is requested'
        ),
        allow_abbrev=False,
    )
    size_caps_parser.set_defaults(func=cmd_size_caps)

    roster_parser = subparsers.add_parser(
        'roster',
        help=(
            'Read the configured review-bot roster, failing closed: an unreadable '
            'roster is an error, never an empty roster'
        ),
        allow_abbrev=False,
    )
    roster_parser.add_argument('--plan-id', required=True)
    roster_parser.set_defaults(func=cmd_roster)

    trigger_bot_parser = subparsers.add_parser(
        'trigger-bot',
        help=(
            'List every bot trigger B must request a fresh review from, required '
            'bots first: the bots whose participation is stale at the current '
            'HEAD, joined with the bots that have stored findings'
        ),
        allow_abbrev=False,
    )
    trigger_bot_parser.add_argument('--plan-id', required=True)
    trigger_bot_parser.add_argument(
        '--required-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated review-bot kinds whose participation is REQUIRED. '
            'They lead the returned list, in this order, and the ones whose '
            'participation is stale are also returned as required_stale_bots. '
            'May be supplied bare (no value), which reads as the empty list.'
        ),
    )
    trigger_bot_parser.add_argument(
        '--optional-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated review-bot kinds whose participation is OPTIONAL. '
            'They follow the required bots in the returned list. A bot in '
            'neither list is not triggered and is returned as unclassified. May '
            'be supplied bare (no value), which reads as the empty list.'
        ),
    )
    trigger_bot_parser.add_argument(
        '--stale-participation-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated bot_kind:evidence_kind pairs — the exact shape '
            'github_pr fetch_findings emits in stale_participation_bots[] at the '
            "current HEAD, so the producer's output forwards here verbatim. Each "
            'names a bot whose review predates the merge candidate; it is listed '
            'whether or not it has a stored finding. A bare bot_kind with no '
            'evidence_kind is rejected as malformed. May be supplied bare (no '
            'value), which reads as the empty list.'
        ),
    )
    trigger_bot_parser.add_argument(
        '--finished-review-bots',
        nargs='?',
        const='',
        default='',
        help=(
            'Comma-separated review-bot kinds holding an admitted FINISHED review of '
            'SOME commit on this pull request, from github_pr fetch_findings '
            'finished_review_bots[]. A bot declaring review_complete_after_handling is '
            'withheld from both trigger lists only when it appears here — a stale '
            'report or a stored finding alone does not prove a review finished. May be '
            'supplied bare (no value), which withholds no bot.'
        ),
    )
    trigger_bot_parser.add_argument(
        '--reviewed-commit-sha',
        nargs='?',
        const='',
        default='',
        help=(
            'The reviewed_commit_sha of the most recent bot-authored stored '
            'finding. Compared with --head-sha: the bots that have stored '
            'findings are joined into the list only when both are supplied and '
            'differ. May be supplied bare (no value), which reads as not '
            'observed and joins none of them.'
        ),
    )
    trigger_bot_parser.add_argument(
        '--head-sha',
        nargs='?',
        const='',
        default='',
        help=(
            'The current worktree HEAD commit. See --reviewed-commit-sha. May '
            'be supplied bare (no value), which reads as not observed and joins '
            'no stored-finding bot.'
        ),
    )
    trigger_bot_parser.add_argument(
        '--pr-number',
        type=int,
        default=None,
        help=(
            'The pull request being worked. Supplying it scopes the stored-finding '
            "population to THAT PR's findings; without it a bot whose finding was filed "
            'for an earlier PR of the same plan is joined and triggered. Omitted, every '
            'stored finding joins and the payload reports store_scope: unscoped.'
        ),
    )
    trigger_bot_parser.set_defaults(func=cmd_trigger_bot)

    args = parser.parse_args(argv)
    rc: int = args.func(args)
    return rc


if __name__ == '__main__':
    sys.exit(main())
