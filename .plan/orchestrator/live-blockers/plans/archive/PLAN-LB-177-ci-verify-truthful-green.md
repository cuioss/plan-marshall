# PLAN-LB-177: `ci-verify` never reports green over a DIRTY merge state, a head with no workflow run, or a population of review-bot contexts

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for `/plan-marshall-runbook-lane` hand-off.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> Source: inbox message `lessons-routing-101` (graded high), source lesson `pm-mcp-core-m2-m4-v2-057`.

## Objective

A truthful-signals defect on the CI signal that gates merge. In a consumer plan's finalize, `ci-verify` recorded "all checks green" while the pull request was in a DIRTY merge state (a conflict with the base after another plan landed) and no CI workflow had run for the head. The green was a count of the review-bot status contexts (CodeRabbit, Sourcery, SonarCloud) treated as CI. The orchestrator caught it before merge. The completion also left no record-step row and no decision entry.

The outline reads `ci_verify.py` and `ci_complete_precondition.py`, which at HEAD carry no reference to the PR merge state and no exclusion of the configured review bots from the check population. The outcome: `ci-verify` is green only when the evaluated population is non-empty, contains no review-bot context, belongs to a workflow run for the current head, and the PR is not DIRTY; the evaluated population is published beside the verdict; and a completion always leaves its record-step row and decision entry.

## Deliverables

1. The population and merge-state rules. `ci-verify` excludes the configured review bots (the `required_bots` and `optional_bots` of the `automatic-review` step, read through the fail-closed `review_completeness roster` read the marketplace already owns, not re-derived) from the check population it evaluates; returns a non-green outcome with its own code when the PR merge state is DIRTY, and with another when no workflow run exists for the head SHA; and publishes the evaluated population (names and count) beside the verdict, so a green is never a count of zero workflows. An unreadable roster or an unreadable merge state refuses, never reads as a pass. The outline names the CI abstraction call that carries the merge state (`tools-integration-ci` already documents `mergeStateStatus`) and reuses it.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:phase-6-finalize, plan-marshall:tools-integration-ci
   - Persona: implementer
2. The completion trail. A `ci-verify` completion always writes its record-step row and a decision-log entry naming the population it evaluated. The outline reproduces the omission against the unfixed tree; if it does not reproduce at HEAD, this deliverable records that and is dropped, not invented.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:manage-logging
   - Persona: implementer
3. Tests pin it, written against the unfixed tree first: a DIRTY merge state is non-green; a head with no workflow run is non-green; review-bot contexts alone are non-green and never counted; a real workflow context beside bot contexts is green and the published population omits the bots; an unreadable roster and an unreadable merge state each refuse; the completion row and decision entry are written. They extend the existing `ci_verify` tests in their existing fixture style (the outline names the file).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- An unknown merge state, an unreadable roster and an absent workflow run each refuse exactly as a red check does.
- The bot exclusion reads the configured roster; no bot name is hard-coded in the gate.
- No change under `.plan/orchestrator/` other than the plan's own inbox message.
- Order inside the plan: reproduce at HEAD first, then deliverable 1, 2, 3 written against the unfixed tree.
- Scope-bloat note: three deliverables, well under the presumptive-split guard.

## Claim Labels

- OBSERVED (re-read at `main` 940ec4b71 on 2026-11-28): a search of `ci_verify.py` and `ci_complete_precondition.py` for `mergeStateStatus`, `mergeable`, `DIRTY`, `required_bots` and `optional_bots` returns no match (confidence 90 that no equivalent check lives under another name in those two files).
- OBSERVED: `mergeStateStatus` is documented only in `tools-integration-ci/standards/pr-operations.md` and `api-contract.md` (sender's grep, not re-run).
- HYPOTHESIS: the merge state is already reachable through a `ci pr view` field the outline reuses (verify-at-outline).
- HYPOTHESIS: the missing record-step row is a call-site omission in the finalize dispatcher and not in `ci_verify.py` (verify-at-outline).
- Owners: PLAN-LB-44 (red-ci-triage-route) and PLAN-LB-25 are shipped, so neither can be amended; this plan is the fix.
- Verify-first clause: the outline settles (a) where the merge state is read from; (b) which test file holds the existing `ci-verify` cases; (c) whether `ci_complete_precondition.py` shares the population logic or only the precondition.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/ci_verify.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/ci_complete_precondition.py`
- HYPOTHESIS: the existing `ci_verify` test file under `test/plan-marshall/phase-6-finalize/` (named at outline)

## Dependencies and Sequencing

- Depends on: none.
- Overlaps with: PLAN-LB-176 lists `ci_verify.py` as a HYPOTHESIS surface (a single file, the outline of that plan settles whether it touches it).
- Adjacent to: `review_completeness.py` (read, not edited) and `tools-integration-ci` (read; edited only if the merge-state read belongs there).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-177-ci-verify-truthful-green.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates and edits NO file under `.plan/orchestrator/` other than its own `inbox/{sender}-{seq}` message.
