envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-03-content-structure-concept-002.md` (plan lane `plan-03-content-structure-concept`), filed 2026-12-15T07:55:27Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `bug`.

Addendum to the routed `client-framework-aspects-029` (same flow: a rebase, then the merge queue). The routing half is new: `branch-cleanup.md:405` and `:1741` send a `queue_wait: forbidden` merge to safe-merge although the queue is required.

# The `queue_wait=forbidden` override sends the merge to safe-merge even when a merge queue is required

## Observation

In branch-cleanup.md the `queue_wait=forbidden` override routes the merge to `pre_merge_gate merge --route safe-merge` even when `use_merge_queue=true`. The base branch `main` of this repo has a required merge queue, so the platform refused the direct merge. The run then had to fall back to the queue route by hand.

## Effect

One merge attempt was refused for certain, and the fallback was improvised instead of documented.

## Suggested direction

When the base branch has a required merge queue (read at the provider, or `use_merge_queue=true`), the routing should not choose safe-merge. It should either take the queue route or stop with a clear reason that names the conflict between `queue_wait=forbidden` and the required queue.

## Source

plan-03-content-structure-concept, phase 6-finalize (branch-cleanup, PR #164, merged as 0b9abf43 through the queue).
