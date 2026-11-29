# PLAN-LB-179: A required bot's quota wait has its own budget and one cap across replacement PRs, and an account-scoped refusal goes straight to the operator

epic: live-blockers
workstream: WS-05

> Staged plan spec — one shippable unit of work, ready for `/plan-marshall-runbook-lane` hand-off.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> Source: inbox message `lessons-routing-103` (operator-graded high, two occurrences), source lessons `pm-mcp-core-m2-m4-v2-075` and `pm-mcp-core-m2-m4-v2-103`.

## Objective

Two consumer plans met a required review bot's free-tier quota refusal. In the first, `automatic-review` fired six times, four `loop_back` firings spent purely waiting on the quota, and the loop-back budget (3) was exhausted at granted 1, spent 4, so the operator had to grant a round to continue. In the second, the rate-window recovery took close-and-reopen three times and the plan's pull request went through four numbers over about five hours, with three operator escalations and the step holding 53% of the plan's tokens. The sender reads three causes: the awaitable-refusal `loop_back` is counted against the same budget that bounds fix-and-recheck rounds; the rate-window attempt counter is keyed per PR number so it restarts at 1 on every replacement PR; and a quota that is account-scoped is not recovered by close-and-reopen, which `automatic-review/SKILL.md` already says in its own decision-log text.

The outcome: waiting on an external quota is bounded by its own budget and its own operator question, the attempt cap holds across close-and-reopen cycles, and a refusal known to be account-scoped does not close and reopen.

## Deliverables

1. The wait budget. The loop-back that follows an awaitable infrastructure refusal (a refused-awaitable return or a rate-window loop-back) is admitted against its own budget source in the `loop_back_budgets` store, not against `plan-marshall:automatic-review`; the fix-and-recheck budget is spent only by rounds that follow a fix commit; and the wait budget escalates with its own operator question. The outline reads the admit call sites in `automatic-review/SKILL.md` and the source keying in `manage-status/scripts/_cmd_loop_back.py`, and reuses the existing admit and grant verbs rather than adding a counter.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:manage-status, plan-marshall:automatic-review
   - Persona: implementer
2. The cap across replacement PRs. The rate-window attempt counter is keyed on the plan and the bot (or bot and head branch), not on the PR number, so a close-and-reopen cycle counts against one cap. The outline reads the storage key behind the claim and attempt calls (the call sites carry `--pr-number`; the key itself was not read by the orchestrator) and settles the key and its migration for an in-flight counter.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:manage-locks, plan-marshall:automatic-review
   - Persona: implementer
3. The account-scoped refusal. A quota refusal whose cause is account-scoped is classified as not recoverable by close-and-reopen and goes straight to the operator decision, with the existing escalation shape. The refusal ETAs the bots state are advisory and the outline does not change how they are parsed; it records whether the cause classification already distinguishes account-scoped from per-PR limits and reuses it.
   - Skills: plan-marshall:ref-code-quality, plan-marshall:automatic-review, plan-marshall:workflow-integration-github
   - Persona: implementer
4. Tests pin it, written against the unfixed tree first: a wait loop-back does not spend the fix-and-recheck budget; a fix-commit loop-back still does; the wait budget exhausts into its own operator question; the attempt counter survives a PR-number change; an account-scoped refusal does not take close-and-reopen. They extend the existing loop-back and rate-window tests in their fixture style (the outline names the files).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- A required bot is never demoted to optional to clear the wait (operator policy: a required reviewer's quota refusal is waited out, never routed around).
- The wait stays bounded and operator-visible; this plan separates its accounting, it does not make it unbounded.
- Order inside the plan: reproduce each cause at HEAD first (the budget increment and the counter key were not read by the sender or the orchestrator), then deliverables 1 to 3, then 4 written against the unfixed tree.
- No change under `.plan/orchestrator/` other than the plan's own inbox message.
- Scope-bloat note: four deliverables, under the presumptive-split guard of about six.

## Claim Labels

- OBSERVED (re-read at `main` 940ec4b71 on 2026-11-28): the loop-back budget is stored in `status.metadata.loop_back_budgets` keyed by source (`_cmd_loop_back.py`), with no wait/fix distinction in the store itself (confidence 85 that the distinction would have to come from the source key the caller passes).
- OBSERVED: `automatic-review/SKILL.md` contains no direct `loop_back_budgets` reference; the admit is made by the generic verb (sender's claim of spent 4 against granted 1 rests on the plan's status record, not re-read).
- HYPOTHESIS: the rate-window attempt counter is keyed by PR number (the claim call sites carry `--pr-number`; verify-at-outline).
- HYPOTHESIS: the awaitable-refusal loop-back and the fix loop-back are admitted under the same source today (verify-at-outline).
- Owners: PLAN-LB-18 (superseded) and PLAN-LB-132 (shipped) owned the quota path; neither can be amended, and this plan is the fix.
- Verify-first clause: the outline settles (a) the source key each loop-back is admitted under; (b) the counter's storage key; (c) whether the cause classification already separates account-scoped refusals.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py`
- HYPOTHESIS: the `manage-locks` rate-window script and its tests (named at outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_re_review.py`

## Dependencies and Sequencing

- Depends on: none.
- Overlaps with: PLAN-LB-180 and PLAN-LB-181 on `automatic-review/SKILL.md`; PLAN-LB-180 is sequenced after this plan because deliverable 3 may remove close-and-reopen for account-scoped refusals, which changes the branch PLAN-LB-180 edits.
- Adjacent to: `phase-6-finalize` item 7a (the main-context wait), read, not edited.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-179-review-quota-wait-budget.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates and edits NO file under `.plan/orchestrator/` other than its own `inbox/{sender}-{seq}` message.
