# PLAN-LB-180: Findings filed on a PR that close-and-reopen replaced are answered on GitHub, or surfaced as unanswered, never read as handled

epic: live-blockers
workstream: WS-05

> Staged plan spec — one shippable unit of work, ready for `/plan-marshall-runbook-lane` hand-off.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> Source: inbox message `lessons-routing-104` (operator-graded high), source lesson `pm-mcp-core-m2-m4-v2-076`.

## Objective

In a consumer plan `automatic-review` Branch 5 closed a pull request and opened a replacement to re-request a review. Five pr-comment findings filed on the original PR (inline bot comments and review bodies) were later triaged and resolved in the findings store (one rejected, one fixed, three taken into account). The respond pass skipped all five as belonging to the earlier PR, so no reply or thread resolution reached GitHub, including the rejection verdict and the fix. The step reported `foreign_stored_findings: 5` and nothing blocked.

The join is scoped by PR on purpose (`automatic-review/SKILL.md` around lines 244 and 281), and Branch 5 with the sequence after it re-binds `{pr_number}` to the replacement PR and says nothing about findings already stored for the old one. The outcome: after a close-and-reopen the findings stored for the replaced PR are either re-homed to the replacement PR with a link to the original thread, or answered on the closed PR, and at minimum the step's return lists the unanswered set so it cannot read as handled.

## Deliverables

1. The orphaned set is handled. The outline reads the respond pass (`workflow-integration-github` `post_responses`) and Branch 5, and settles between re-homing the pending findings to the replacement PR and posting on the closed PR; whichever it settles on, the unanswered set of the replaced PR is carried in the step's return (the ids, not only the count `foreign_stored_findings`) and a non-empty unanswered set is never reported as handled.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:automatic-review, plan-marshall:workflow-integration-github
   - Persona: implementer
2. Tests pin it, written against the unfixed tree first: findings stored for a replaced PR are answered or surfaced after a close-and-reopen; the return lists their ids; findings of the current PR are unchanged; a PR-scoped join still excludes foreign findings from the ordinary respond pass. They extend the existing respond-pass tests in their fixture style (the outline names the file).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The PR-scoped join stays deliberate; this plan adds a path for the replaced PR's findings and does not widen the ordinary join.
- An unanswered finding is never silently dropped: it is answered, re-homed, or listed.
- Order inside the plan: reproduce at HEAD first (the respond-pass code was not re-read by the sender or the orchestrator), then deliverable 1, then 2 written against the unfixed tree.
- No change under `.plan/orchestrator/` other than the plan's own inbox message.
- Scope-bloat note: two deliverables, well under the presumptive-split guard.

## Claim Labels

- OBSERVED (sender, read at `bb32dd156`, not re-read here): Branch 5 and the sequence after it re-bind `{pr_number}` to the new PR and say nothing about findings stored for the old one.
  - verdict: corroborated | checked_at: 7c5cb1bd0cafbcb76679a2c10113733a8b016d34 | by: live-blockers/analyze | rescoped: n/a | evidence: Branch 5 (automatic-review/SKILL.md:1039-1072) still re-binds {pr_number} and says nothing about findings stored for the replaced PR; PLAN-LB-179 narrowed its entry to the per-PR case only
- OBSERVED (re-read at `main` 7c5cb1bd0): the respond pass skips foreign-PR findings with a `belongs_to_pr_{n}` reason (`github_pr.py:3619-3620`) and lists each one in its own `skipped` return as `{hash_id, reason}`, so the ids exist at the pass; the count `foreign_stored_findings` is not produced anywhere under `workflow-integration-github/scripts`, so the step's return is where the ids are dropped (verify-at-outline: where the count is composed).
  - verdict: corroborated | checked_at: 7c5cb1bd0cafbcb76679a2c10113733a8b016d34 | by: live-blockers/analyze | rescoped: n/a | evidence: github_pr.py:3613-3621 skips a finding whose pr_number differs with reason belongs_to_pr_{n} and records {hash_id, reason} in skipped; the claim was rewritten at this sha to say so
- HYPOTHESIS: Sonar context named in the source is incidental; Sonar is not enabled and the ask does not depend on it.
- Owner: PLAN-LB-132 (pr-scoped staleness) is shipped, so it cannot be amended.
- OBSERVED (re-read at `main` 7c5cb1bd0): PLAN-LB-179 (#2055) landed and Branch 5 (`automatic-review/SKILL.md:1039-1072`) is now reached only for a per-PR or unobserved quota scope; an account-scoped refusal escalates at Branch 1 and never closes and reopens (`:1050`). Branch 5 still re-binds `{pr_number}` and says nothing about findings stored for the replaced PR, so the gap this spec closes stands.
- Verify-first clause: the outline settles (a) whether re-homing or answering on the closed PR is feasible through the CI abstraction; (b) the respond pass's skip site, now known (`github_pr.py:3614-3621`), and where the step's `foreign_stored_findings` count is composed; (c) answered above: Branch 5 survives for the per-PR case only.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md`
- HYPOTHESIS: the `workflow-integration-github` respond-pass script and its tests (named at outline)

## Dependencies and Sequencing

- Depends on: PLAN-LB-179, landed as #2055; it narrowed Branch 5 of `automatic-review/SKILL.md` to the per-PR case. No launch hold remains.
- Overlaps with: PLAN-LB-181 on `automatic-review/SKILL.md`.
- Adjacent to: the findings store and `manage-findings` (read, not edited).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-180-close-and-reopen-orphaned-findings.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates and edits NO file under `.plan/orchestrator/` other than its own `inbox/{sender}-{seq}` message.
