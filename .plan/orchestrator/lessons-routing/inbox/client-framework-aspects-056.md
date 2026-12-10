envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:27Z

component=plan-marshall:workflow-integration-git
category=improvement

# A rebase in branch cleanup rewrites commit SHAs and the change ledger is not remapped, so attribution degrades to declared_only

A rebase in branch cleanup rewrites every plan commit SHA and the change ledger is not remapped, so the review attribution degrades to `declared_only` for the rest of the plan.

## What happened

In plan plan-12-open-items-sweep (PR #925), branch cleanup found `main` had moved with an overlapping content conflict (#926, JDK 27 malformed `Content-Length` framing in the plan's two core client files). The operator chose "Rebase and force-push, resolving the conflicts". The rebase onto `main` (new head 33e68ac0) rewrote every plan commit SHA. The change ledger still named the pre-rebase SHAs, so `review_support attribution` answered `declared_only / commit_not_on_branch` for all six deliverables (attributed count 0). The review rounds after the rebase derived their scope by hand from the declared file lists and the live footprint, and six files the ledger had attributed beyond the declarations resurfaced as `unrequested_change` candidates to be re-judged against earlier verdicts.

The ledger-remap procedure exists, but only in the sync-baseline step: `finalize-step-sync-baseline.md` (plugin 0.1.2133, lines 221-262) runs `manage-change-ledger remap` after a rebase it performs itself. No other finalize standard mentions `remap`, and the plan's work log holds no remap record after the cleanup rebase.

## Why it matters

The attribution that review rounds rely on to tell sanctioned changes from unrequested ones disagrees with the branch for the rest of the plan, and every round after the rebase pays for it with manual scope derivation.

## Rule

- Any step that rebases the plan branch (sync-baseline, branch cleanup, a conflict resolution) runs the ledger remap afterwards, or the branch-cleanup rebase path calls the same remap procedure the sync-baseline step uses.
- When the remap cannot run, the step records that attribution is `declared_only` and says so to the next review round.

## Context

- Component: `plan-marshall:workflow-integration-git` (branch cleanup) and `manage-change-ledger remap`.
- Source: inbox message plan-12-open-items-sweep-015 of epic api-sheriff-seams, 2026-11-19. The candidate said branch cleanup "did not run" the remap; the lane's own correction in the landing message says the logs only show that no remap was recorded, and the orchestrator confirmed only that: no `remap` line in the plan's `work.log` or `decision.log`, and `remap` in no finalize standard except sync-baseline. Whether the branch-cleanup firing called a remap that logged nothing was not checked.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-19-07-007` (created 2026-11-19, status active); removed there once this message is on main.
