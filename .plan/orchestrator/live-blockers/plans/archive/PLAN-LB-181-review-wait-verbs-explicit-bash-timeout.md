# PLAN-LB-181: Every review-bot wait call carries an explicit Bash timeout above its own wait, so the host never backgrounds a result-bearing call

epic: live-blockers
workstream: WS-05

> Staged plan spec — one shippable unit of work, ready for `/plan-marshall-runbook-lane` hand-off.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> Source: inbox message `lessons-routing-105` (operator-graded high; evidence for the leaf-stall filing `lessons-routing-090`), source lesson `pm-mcp-core-m2-m4-v2-074`.

## Objective

In three automatic-review rounds of one consumer plan the host moved leaf calls to the background after 180 s: `ci pr wait-for-comments --timeout 180` (twice) and a `github_re_review` call whose output was still empty when the leaf finished. One leaf then stopped waiting on its own background work and reported only on a later notification. The execution-context leaf contract forbids backgrounding a result-bearing call. The sender's reading is that the wait verbs are invoked without an explicit Bash timeout above their own wait, so the host default moves them to the background.

The documented wait invocations in `automatic-review/SKILL.md` (the `pr wait-for-comments` call and every `github_re_review re-review` call) carry no Bash timeout statement, and the document states that the wrapper is the only timeout authority. The outcome: each documented wait call states the Bash timeout it must be issued with (its own wait plus a margin, within the harness ceiling), and the workflow states that a backgrounded result-bearing call is a contract violation.

## Deliverables

1. The timeouts are stated. Every documented `pr wait-for-comments` and `github_re_review re-review` await call in `automatic-review/SKILL.md` and in the branch-cleanup re-review standard it shares the contract with names the explicit Bash timeout (wait seconds plus margin, derived from the same parameter the call passes as `--timeout`, never a second constant), and the workflow states that a result-bearing call moved to the background is a contract violation the leaf reports as such. The outline reads `lessons-routing-090` and the plan that owns the branch-cleanup leaf stall first, because the two may share one fix, and reads the harness ceiling the finalize docs already name for build calls so the wording is reused.
   - Skills: plan-marshall:ref-code-quality, plan-marshall:automatic-review, plan-marshall:phase-6-finalize, pm-documents:ref-documentation
   - Persona: implementer
2. A guard pins it. A test extracts every documented wait invocation in those documents and asserts a timeout statement accompanies each, failing if the extraction yields nothing and written against the unfixed tree first. The outline extends an existing documented-invocation guard if one covers these documents; otherwise it adds the narrowest test in the existing fixture style.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The timeout derives from the call's own wait parameter; no second constant is introduced.
- The report rests on the sender's chat and script-cost evidence, which was not verified at HEAD by the orchestrator; the outline confirms the missing statement at HEAD (the documented calls read at `main` carry none) before changing anything.
- No change under `.plan/orchestrator/` other than the plan's own inbox message.
- Order inside the plan: reproduce at HEAD first, then deliverable 1, then 2 written against the unfixed tree.
- Scope-bloat note: two deliverables, well under the presumptive-split guard.

## Claim Labels

- OBSERVED (re-read at `main` 940ec4b71 on 2026-11-28): `automatic-review/SKILL.md` invokes `ci pr wait-for-comments --timeout {review_bot_buffer_seconds}` (around line 378) and `github_re_review re-review ... --timeout {re_review_await_timeout_seconds}` (lines around 295, 672, 936, 1188, 1429) with no accompanying Bash timeout statement (confidence 80; the surrounding prose of each site was not read in full).
  - verdict: corroborated | checked_at: 7c5cb1bd0cafbcb76679a2c10113733a8b016d34 | by: live-blockers/analyze | rescoped: n/a | evidence: automatic-review/SKILL.md:292 (re-review --timeout) and :378 (pr wait-for-comments) still carry no Bash timeout statement; a search for 'Bash timeout' in the file returns nothing; line numbers moved with PLAN-LB-179 but the sites are the same
- OBSERVED: the document states that the wrapper is the only timeout authority (around line 196).
  - verdict: corroborated | checked_at: 7c5cb1bd0cafbcb76679a2c10113733a8b016d34 | by: live-blockers/analyze | rescoped: n/a | evidence: automatic-review/SKILL.md:196 still says the wrapper is the only timeout authority
- HYPOTHESIS: the host's auto-background limit (180 s in the report) is below the configured waits (verify-at-outline against the defaults of `review_bot_buffer_seconds` and `re_review_await_timeout_seconds`).
- HYPOTHESIS: `lessons-routing-090` and this plan share one fix at the leaf-dispatch layer (verify-at-outline).
- Verify-first clause: the outline settles (a) the exact Bash timeout formula; (b) whether the leaf-dispatch contract already carries the rule so the change is a pointer; (c) the documents that issue these calls beyond `automatic-review/SKILL.md`.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup-rereview.md`
- HYPOTHESIS: a documented-invocation guard test (named at outline)

## Dependencies and Sequencing

- Depends on: none.
- Overlaps with: PLAN-LB-179 and PLAN-LB-180 on `automatic-review/SKILL.md`. Different sections; sequence after PLAN-LB-179 lands if the outline touches the rate-window sections.
- Adjacent to: `lessons-routing-090` (the leaf-stall filing).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-181-review-wait-verbs-explicit-bash-timeout.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates and edits NO file under `.plan/orchestrator/` other than its own `inbox/{sender}-{seq}` message.
