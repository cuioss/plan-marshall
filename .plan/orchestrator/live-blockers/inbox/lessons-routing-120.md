envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-15T15:14:16Z

**Severity:** high (operator ruling, borderline medium/high)
**Bundle:** plan-marshall (phase-6-finalize)

**Defect.** A `queue_wait: forbidden` verdict from the pre-rebase conflict gate routes the merge to `pre_merge_gate merge --route safe-merge` even when `use_merge_queue == true`. On a base branch whose rules REQUIRE a merge queue the platform refuses that direct merge, so the documented route fails deterministically on that path and the run has to improvise the queue route by hand.

**Ground truth at `4c796d0b8` (re-read by the orchestrator):**
- `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md:405` — "a `queue_wait: forbidden` verdict from the conflict gate OVERRIDES this skip … and merges directly rather than enqueueing".
- `branch-cleanup.md:1741` — "while it is `forbidden` the merge goes through `pre_merge_gate merge --route safe-merge` even when `use_merge_queue == true`". No branch handles a base that requires the queue.

**Consumer evidence:** Audit-Notary `plan-03-content-structure-concept`, PR #164 (merged as 0b9abf43 through the queue after a refused direct merge). Related, same flow: `client-framework-aspects-029` (archived low: `record-merge` refuses `action=rebased` with `merge_mechanism=merge_queue`).

**Source:** `ui-extensibility-033`. Message body in `lessons-routing/inbox/archive/ui-extensibility/`.

**Ask:** when the base branch has a required merge queue (read at the provider, or `use_merge_queue=true` as the declared signal), do not choose safe-merge — take the queue route, or stop with a reason naming the conflict between `queue_wait=forbidden` and the required queue.
