envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:24Z

component=plan-marshall:tools-integration-ci
category=improvement

# A merge-queue enqueue can leave GitHub auto-merge armed and the CI abstraction has no disarm verb before a head rewrite

A queue enqueue can leave GitHub auto-merge armed on the PR, and a head rewrite (rebase, force-push, a fix loop-back) must disarm it first; the CI abstraction needs a disarm verb and the enqueue return should say that it armed auto-merge.

## What happened

In plan plan-10-client-and-cache-residuals (PR #920) the PR was ejected from the merge queue and then conflicted with main, and the operator authorized a rebase and force-push. The plan's decision log records (`logs/decision.log:173`, read): "The enqueue had armed GitHub auto-merge (merge_method MERGE) on the PR; disarmed it with `gh pr merge --disable-auto` so the PR cannot enqueue and merge before the head-dependent finalize steps re-run on the rebased head." That is a direct `gh` call outside the CI abstraction. The final barrier line (`:184`, "auto-merge off") checks it at merge time, but nothing checked it at re-entry time.

Not general: the orchestrator's own landing of the ledger PR #922 the same day reported `auto_merge_armed: false` after the same `ci pr merge-queue` call, so whether an enqueue arms auto-merge depends on the PR or the queue state, and the lane's inference that the earlier enqueue armed it was not re-run.

## Why it matters

- With auto-merge armed, a rebased head could have been enqueued and merged as soon as CI went green, before code review, functional review and the pre-push gate ran again on it.
- A caller that needs a raw `gh` call to undo a state the abstraction set has no sanctioned way to do it.

## Rule

- The `pr merge-queue` return states whether auto-merge is armed, and the CI abstraction offers a matching disarm verb.
- Any branch-cleanup re-entry that rewrites the head disarms auto-merge first; the merge barrier treats "auto-merge on" at a non-final head as a blocker.

## Context

- Component: `plan-marshall:tools-integration-ci` (`pr merge-queue`) and `plan-marshall:phase-6-finalize` (branch-cleanup re-entry).
- Source: inbox message plan-10-client-and-cache-residuals-002 of epic api-sheriff-seams, 2026-11-18. The orchestrator read `logs/decision.log:173` and `:184` of the archived plan; the lane's wording on the re-entry gap is its own.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-18-13-002` (created 2026-11-18, status active); removed there once this message is on main.
