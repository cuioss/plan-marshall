# PLAN-LB-211: The review gate reads a bot's in-place discharge and its post-resolution reopening, and the lane records which named skills it loaded

epic: live-blockers
workstream: WS-05

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-211-review-and-skill-evidence-gaps-in-the-lane.md` and is queued as one row file,
> `queue/PLAN-LB-211.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Three reads on the review path give a wrong or empty answer. A review bot that discharges its finding by editing its
original comment in place ("Addressed in `<sha>`") leaves the original defect wording in the comment body, so
`runbook_lane review-gate` reports `thread_concern_remains` and the merge gate stays red. A review bot that reopens its
own finding in an already-resolved thread is never filed, because `fetch_findings` drops every comment of a resolved
thread as noise, so `count_stored: 0` reads as a clean head. And a runbook lane records no evidence that the global
skills a spec names as standing constraints were loaded, so a lane that ignored an operator constraint cannot be told
from one that honoured it. This plan fixes the three reads and the evidence.

## Deliverables

1. Read an in-place bot discharge as a discharge. In the review gate, a resolved thread whose last bot comment was edited
   in place after the resolution to append an acknowledgement is not a remaining concern: either the comment's
   `updated_at` after the resolution, or an acknowledgement pattern in the appended text, or marker matching only
   against text written after the thread's last non-bot reply (settle at outline which). A bot comment that restates the
   defect and is answered still counts as a remaining concern. Consumer-visible fields with one criterion each:
   `merge_allowed`, `reason` and the concern rows of the verdict; the edges are an edited-in-place acknowledgement
   (discharged), a later bot comment without a marker (discharged, unchanged), a restated defect answered by a human
   (remains, unchanged), a thread with no bot comment (no concern, unchanged) and an edit that appends a marker
   (remains).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. File a bot comment that post-dates its thread's resolution. In `fetch_findings`, a reviewer-bot comment posted after
   the thread was resolved is filed as a finding (or, at minimum, reported in the result as a skipped follow-up with its
   comment id), so `count_stored: 0` can never stand for a head a bot has reopened; a resolved thread whose comments all
   pre-date the resolution is still skipped as noise. Settle at outline whether the refusal-notice classification
   (`_is_refusal_notice`) also catches CodeRabbit's single-comment review. Consumer-visible fields with one criterion
   each: `count_stored`, `count_skipped_noise`, the new follow-up report and `participated_bots`; the edges are a bot
   reply after the resolution, a human reply after the resolution (still noise), a bot comment before it (noise,
   unchanged) and a thread with no resolution time.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Record which global skills a runbook lane loaded. At lane start, resolve each global skill named in a standing-constraint
   bullet of a recognised form (settle the form at outline) and record `loaded` or `not loaded` per skill in the progress
   record, reporting an unresolvable one the way `named_skill_not_found` is reported for a `Skills:` entry; state the
   recognised form and the record once in `runbook-lane/SKILL.md`. The probing of `Skills:` lines does not change.
   Consumer-visible fields with one criterion each: the per-skill progress record rows and the stop code for an
   unresolvable skill; the edges are a spec with one resolvable and one unresolvable global skill (both outcomes stated),
   a spec naming none (no row, no stop), a bare name beside a `bundle:skill` notation and a skill named in prose that
   is not a recognised bullet (not probed, stated).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
4. Cover deliverables 1 to 3 with tests that fail when the behaviour is removed, each with a matched control that
   differs in the one variable, asserting on the written progress rows and the verdict bytes rather than only on
   returned counts; and state deliverable 3 in `runbook-lane/SKILL.md` beside its other probes. A test whose assertion
   the change alters is rewritten with the reason stated, never deleted.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The review gate fails closed: a comment it cannot place as discharged keeps the thread a remaining concern.
- A finding filed for a post-resolution bot comment carries the comment id so it is traceable; it never overwrites a
  stored finding.
- `fetch_findings` keeps skipping resolved threads whose comments all pre-date the resolution.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: `_thread_concern_remains` tests the concern markers against the whole lower-cased body of the last BOT
  comment of a thread, and only a later bot comment without a marker is the discharge
  (`runbook-lane/scripts/runbook_lane.py:4614-4628`, re-read at `cba678aa6`); the markers are at `:3157-3165` (re-read by
  the lessons sweep at `4c796d0b8`).
- OBSERVED: `cmd_fetch_findings` skips already-resolved threads silently as `count_skipped_noise`
  (`workflow-integration-github/scripts/github_pr.py:1654`, docstring pre-filter 1, read at `cba678aa6`); no later stage is
  recorded as distinguishing a bot reply posted after the resolution.
- OBSERVED: `_skill_probe_paths` / `_skill_exists` take a `bundle:skill` notation only (`runbook_lane.py:474-481`, read
  by the lessons sweep) and `runbook-lane/SKILL.md:626-636` probes and lists only declared `Skills:` entries.
- OBSERVED: consumer evidence is TokenSheriff PR #988 (an in-place "Addressed in <sha>" left the gate red), Audit-Notary
  PR #149 review 6321283047 on head 1669858 (one inline comment, `count_stored: 0`) and an orchestrated client epic's
  runbook-lane landings reporting named skills never loaded; the figures are the consumers' reports.
- HYPOTHESIS: the Sourcery original comment matched a concern marker because its defect wording contains one — confirm/
  refute at outline by reproducing `_thread_concern_remains` against a resolved thread whose only bot comment was edited
  in place (`runbook_lane.py` § `_CONCERN_REMAINS_MARKERS`); the matching marker was not identified.
- HYPOTHESIS: the provider's comment payload carries a usable `updated_at` and the thread's resolution time for both
  reads — confirm/refute at outline by reading `github_pr.py` § the review-thread query and `runbook_lane.py` § the
  review-gate comment read (verify-at-outline).
- Verify-first clause: settle at outline which discharge signal deliverable 1 uses and whether the resolution time is
  available to deliverable 2; if not, deliverable 2 reports the skipped follow-up and states the limit.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane.py`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate.py`
- OBSERVED: `test/plan-marshall/workflow-integration-github/test_github_pr_fetch_findings.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none observed; no other live or staged spec declares these files
- Adjacent to: PLAN-LB-210 reads the review gate's verdict for the landing counts and changes no gate logic; the
  `Skills:` line probing is deliberately outside this plan.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-211-review-and-skill-evidence-gaps-in-the-lane.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
